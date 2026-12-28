# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Gestion de l'état JSON, de la pseudonymisation et des rapports d'audit."""

from collections import Counter, defaultdict
import hashlib
import json
import os
from typing import Any, DefaultDict, Dict, List, Set, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.residual_name_scanner import ResidualNameScanner
from doc_anonymizer.text_utils import DocumentTextUtils


class AuditAndStateManager:
    """
    Gère la persistance JSON de reprise, la pseudonymisation SHA-256,
    les statistiques du tableau de bord et les rapports d'audit.
    """

    PAIR_PATTERN = ResidualNameScanner.PAIR_PATTERN
    TITLE_PATTERN = ResidualNameScanner.TITLE_PATTERN
    MASKED_PREFIXES = ResidualNameScanner.MASKED_PREFIXES
    COMPOUND_PLACE_PARTICLES = ResidualNameScanner.COMPOUND_PLACE_PARTICLES
    COMMON_FRENCH_STOPWORDS = ResidualNameScanner.COMMON_FRENCH_STOPWORDS
    AMBIGUOUS_FIRST_NAMES = ResidualNameScanner.AMBIGUOUS_FIRST_NAMES

    def __init__(self, config: PipelineConfig, rules: ContactRulesLoader) -> None:
        """Initialise le gestionnaire d'état, les compteurs et l'analyseur résiduel."""
        self.config: PipelineConfig = config
        self.rules: ContactRulesLoader = rules
        self.scanner: ResidualNameScanner = ResidualNameScanner(config, rules)
        self.already_processed: Set[str] = set()
        self.auto_cache: Dict[str, str] = {}
        self.counters: Dict[str, int] = {"TEL": 1, "EMAIL": 1}
        self.pair_counter: Counter[str] = Counter()
        self.files_by_name: DefaultDict[str, Set[str]] = defaultdict(set)
        self.canonical_labels: Dict[str, str] = {}
        self.file_idx: int = 1
        self.written_batches: int = 0
        self.stats: Dict[str, Any] = {
            "documents_traites": 0,
            "noms_masques": 0,
            "coordonnees_masquees": 0,
            "identifiants_masques": 0,
            "lieux_dates_masques": 0,
            "par_categorie": {},
            "zip_ignores": [],
        }

    @staticmethod
    def _phonetic_french_key(word: str) -> str:
        """Délègue le calcul de clé phonétique à ResidualNameScanner."""
        return ResidualNameScanner.phonetic_french_key(word)

    def _is_plausible_pair(self, p1: str, p2: str) -> bool:
        """Délègue la validation d'une paire candidate à ResidualNameScanner."""
        return self.scanner.is_plausible_pair(p1, p2)

    def _canonicalize_key(self, raw_key: str) -> Tuple[str, str]:
        """Ordonne une paire en 'Prénom Nom' grâce au référentiel des prénoms."""
        tokens: List[str] = raw_key.strip().split()
        if len(tokens) == 2:
            p1, p2 = tokens
            f1: bool = self.rules.is_first_name(p1)
            f2: bool = self.rules.is_first_name(p2)
            first_tok, last_tok = (p2, p1) if (f2 and not f1) else (p1, p2)
            display_first: str = ResidualNameScanner.format_first_name_case(first_tok)
            display_label: str = f"{display_first} {last_tok}"
        else:
            display_label = raw_key.strip()

        norm_id: str = DocumentTextUtils.normalize_word(display_label)
        existing: str = self.canonical_labels.get(norm_id, "")
        if not existing or (existing.isupper() and not display_label.isupper()):
            self.canonical_labels[norm_id] = display_label
        return norm_id, self.canonical_labels[norm_id]

    def load(self) -> None:
        """Restaure, filtre et fusionne l'état JSON depuis le disque s'il existe."""
        os.makedirs(self.config.results_dir, exist_ok=True)
        if not os.path.exists(self.config.resume_state_file):
            return
        try:
            with open(self.config.resume_state_file, "r", encoding="utf-8") as f:
                st: Dict[str, Any] = json.load(f)
            self.already_processed = set(st.get("fichiers_traites", []))
            self.auto_cache = st.get("cache_auto", {})
            self.counters = st.get("compteurs", {"TEL": 1, "EMAIL": 1})
            self.file_idx = st.get("idx_fichier", 1)
            self.written_batches = st.get("nb_lots_ecrits", 0)
            if isinstance(st.get("stats_anonymisation"), dict):
                self.stats.update(st["stats_anonymisation"])

            raw_counts: Dict[str, int] = st.get("compteur_paires", {})
            raw_files: Dict[str, List[str]] = st.get("fichiers_par_nom", {})
            for raw_name, count in raw_counts.items():
                if not self.scanner.is_entry_still_valid(raw_name):
                    continue
                norm_id, _ = self._canonicalize_key(raw_name)
                self.pair_counter[norm_id] += int(count)
                self.files_by_name[norm_id].update(raw_files.get(raw_name, []))
        except Exception:
            pass

    def save(self) -> None:
        """
        Sauvegarde l'état courant et les statistiques sur le disque de façon atomique.
        """
        os.makedirs(self.config.results_dir, exist_ok=True)
        exported_counts: Dict[str, int] = {
            self.canonical_labels.get(nid, nid): cnt
            for nid, cnt in self.pair_counter.items()
        }
        exported_files: Dict[str, List[str]] = {
            self.canonical_labels.get(nid, nid): sorted(paths)
            for nid, paths in self.files_by_name.items()
        }
        payload: Dict[str, Any] = {
            "fichiers_traites": sorted(self.already_processed),
            "idx_fichier": self.file_idx,
            "nb_lots_ecrits": self.written_batches,
            "cache_auto": self.auto_cache,
            "compteurs": self.counters,
            "compteur_paires": exported_counts,
            "fichiers_par_nom": exported_files,
            "stats_anonymisation": self.stats,
        }
        DocumentTextUtils.atomic_write_text(
            self.config.resume_state_file,
            json.dumps(payload, ensure_ascii=False, indent=2),
        )

    def pseudonymize_id(self, raw_val: str, category: str) -> str:
        """Remplace un téléphone ou e-mail par son alias ou un jeton SHA-256."""
        norm_id: str = DocumentTextUtils.normalize_identifier(raw_val)
        if norm_id in self.rules.contacts_id:
            return self.rules.contacts_id[norm_id]
        salted: bytes = (norm_id + self.config.secret_salt).encode("utf-8")
        digest: str = hashlib.sha256(salted).hexdigest()[:10]
        if digest not in self.auto_cache:
            self.auto_cache[digest] = f"{category}_{self.counters[category]:03d}"
            self.counters[category] += 1
        return self.auto_cache[digest]

    def scan_residual_names(self, text: str, display_path: str) -> None:
        """Détecte et regroupe les noms propres résiduels via ResidualNameScanner."""
        for raw_candidate in self.scanner.extract_candidates_from_text(text):
            norm_id, _ = self._canonicalize_key(raw_candidate)
            self.pair_counter[norm_id] += 1
            self.files_by_name[norm_id].add(display_path)

    @staticmethod
    def _audit_sort_key(entry: Tuple[str, str, int]) -> Tuple[int, str]:
        """
        Trie les entrées d'audit par fréquence décroissante puis ordre alphabétique.
        """
        _, display_name, count = entry
        return (-count, display_name.lower())

    @staticmethod
    def build_default_audit_alias(display_name: str) -> str:
        """Calcule l'alias initial par défaut pour un nom candidat."""
        clean_cand: str = display_name.strip()
        tokens: List[str] = [t for t in clean_cand.split() if t]
        if len(tokens) >= 2:
            return f"{tokens[0]} {tokens[-1][:1].upper()}."
        return f"{clean_cand[:1].upper()}." if clean_cand else ""

    def _format_audit_entry(
        self, norm_id: str, display_name: str, count: int, pad_width: int
    ) -> Tuple[str, str]:
        """Formate une ligne du rapport détaillé et du fichier copier-coller."""
        short_names: List[str] = sorted(
            {os.path.basename(p) for p in self.files_by_name[norm_id]}
        )
        preview: str = ", ".join(short_names[:3])
        extra: int = len(short_names) - 3
        if extra > 0:
            preview += f" (+{extra} autre(s))"

        suggestion = self.scanner.suggest_alias_from_fuzzy_last_name(display_name)
        if suggestion:
            suggested_alias, close_last = suggestion
            rule_col: str = f"{display_name:<{pad_width}} = {suggested_alias}"
            detailed: str = (
                f"{rule_col}   # [{count:>3}x] (Proche de '{close_last}') {preview}\n"
            )
            copy_line: str = f"{display_name} = {suggested_alias}\n"
            return detailed, copy_line

        default_alias: str = self.build_default_audit_alias(display_name)
        rule_col = f"{display_name:<{pad_width}} = {default_alias or 'A_MASQUER'}"
        detailed = f"{rule_col}   # [{count:>3}x] {preview}\n"
        copy_line = f"{display_name} = {default_alias}\n"
        return detailed, copy_line

    def write_report(self) -> int:
        """
        Génère residual_names_audit.txt et residual_names_copy.txt de façon atomique.
        """
        manual_name: str = os.path.basename(self.config.manual_contacts_file)
        copy_name: str = os.path.basename(self.config.audit_copy_file)
        results: List[Tuple[str, str, int]] = sorted(
            [
                (nid, self.canonical_labels.get(nid, nid), cnt)
                for nid, cnt in self.pair_counter.items()
                if cnt >= self.config.min_audit_occurrences
            ],
            key=self._audit_sort_key,
        )
        sep_main: str = "=" * 78
        sep_sub: str = "-" * 78
        report_lines: List[str] = [
            f"# {sep_main}\n# RAPPORT D'AUDIT DES NOMS PROPRES RÉSIDUELS\n",
            (
                f"# Fichiers analysés : {len(self.already_processed)} | Noms détectés :"
                f" {len(results)} | Seuil min : {self.config.min_audit_occurrences}x\n"
            ),  # fmt: skip
            f"# {sep_main}\n# MODE D'EMPLOI :\n",
            (
                f"#   1. Ouvrez '{copy_name}' pour récupérer directement les lignes"
                " 'Prénom Nom = Alias' pré-remplies.\n"
            ),  # fmt: skip
            (
                "#   2. Ajustez l'alias si besoin (ex: Prénom I.) et collez-les dans"
                f" '{manual_name}' (jamais écrasé).\n"
            ),  # fmt: skip
            (
                "#   3. Ajoutez les faux positifs récurrents dans 'excluded_words'"
                f" (config.ini).\n# {sep_sub}\n\n"
            ),  # fmt: skip
        ]
        copy_lines: List[str] = []
        if not results:
            report_lines.append("Aucun nouveau nom propre résiduel probable détecté.\n")
        else:
            pad_width: int = max(len(disp) for _, disp, _ in results) + 1
            tiers = [
                (
                    " PRIORITÉ HAUTE (5 occurrences et plus)",
                    [x for x in results if x[2] >= 5],
                ),
                (
                    " PRIORITÉ MOYENNE (2 à 4 occurrences)",
                    [x for x in results if 2 <= x[2] <= 4],
                ),
                (
                    " OCCURRENCES UNIQUES (1 seule apparition)",
                    [x for x in results if x[2] == 1],
                ),
            ]
            for title, items in tiers:
                if not items:
                    continue
                report_lines.append(
                    f"# {sep_sub}\n# {title} — {len(items)} entrée(s)\n# {sep_sub}\n"
                )
                for nid, disp, count in items:
                    det_ln, cp_ln = self._format_audit_entry(
                        nid, disp, count, pad_width
                    )
                    report_lines.append(det_ln)
                    copy_lines.append(cp_ln)
                report_lines.append("\n")

        DocumentTextUtils.atomic_write_text(
            self.config.audit_report_file, "".join(report_lines)
        )
        DocumentTextUtils.atomic_write_text(
            self.config.audit_copy_file, "".join(copy_lines)
        )
        return len(results)
