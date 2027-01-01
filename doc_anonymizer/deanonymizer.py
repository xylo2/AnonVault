# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Analyse des retours IA et restitution nominative via TextAnonymizer."""

import re
from typing import Any, Callable, Dict, List, Set, Tuple
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.deanon_matcher_helpers import (
    DOC_REF_RE,
    GENERIC_TOKEN_RE,
    INITIAL_PAIR_RE,
    TITLE_INITIAL_RE,
    TITLE_PREFIXES,
    build_proposal_entry,
    extract_snippet,
    looks_like_anonymized_doc_ref,
    match_people_by_initial,
)
from text_anonymizer.deanonymizer import (
    DocumentDeanonymizer as _LibDocumentDeanonymizer,
)


class DocumentDeanonymizer:
    """Analyse les retours IA bruts et suggère les restitutions nominatives."""

    GENERIC_TOKEN_RE = GENERIC_TOKEN_RE
    TITLE_INITIAL_RE = TITLE_INITIAL_RE
    INITIAL_PAIR_RE = INITIAL_PAIR_RE
    DOC_REF_RE = DOC_REF_RE
    TITLE_PREFIXES = TITLE_PREFIXES

    def __init__(self, paths: Dict[str, str]) -> None:
        """Initialise l'analyseur et charge le catalogue de correspondances."""
        self.paths: Dict[str, str] = paths
        self.catalog: DeanonCatalogLoader = DeanonCatalogLoader(paths)
        self.catalog.load_all()
        self.alias_to_candidates = self.catalog.alias_to_candidates
        self.token_to_candidates = self.catalog.token_to_candidates
        self.doc_ref_to_candidates = self.catalog.doc_ref_to_candidates
        self.known_dates = self.catalog.known_dates
        self.known_locations = self.catalog.known_locations
        self.known_children_first_names = self.catalog.known_children_first_names
        self.all_known_people = self.catalog.all_known_people
        self.all_known_surnames = self.catalog.all_known_surnames

    @staticmethod
    def archive_input_file(source_path: str, archive_dir: str) -> str:
        """Archive le document brut retourné par l'IA dans retour_ia_brut/."""
        return DeanonFileIO.archive_input_file(source_path, archive_dir)

    @staticmethod
    def read_document_text(file_path: str) -> str:
        """Lit le texte d'un document retour IA (.txt, .md, .docx, .odt, .rtf)."""
        return DeanonFileIO.read_document_text(file_path)

    @staticmethod
    def _extract_snippet(text: str, pos: int, length: int, radius: int = 45) -> str:
        """Extrait un aperçu contextuel autour d'une occurrence détectée."""
        return extract_snippet(text, pos, length, radius)

    def _append_people_choices(self, token: str, add_fn: Callable[[str], None]) -> None:
        """Complète les choix probables à partir des initiales d'une personne."""
        raw_tokens: List[str] = [t for t in token.strip().split() if t]
        if not raw_tokens:
            return
        title_prefix: str = ""
        first_tok: str = next(iter(raw_tokens))
        if first_tok.lower() in self.TITLE_PREFIXES:
            title_prefix = first_tok
            raw_tokens = raw_tokens[1:]
        if not raw_tokens:
            return
        last_tok: str = raw_tokens[-1]
        is_init = bool(re.fullmatch(r"[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]\.", last_tok))
        last_initial: str = last_tok.rstrip(".").upper() if is_init else ""
        first_given: str = (
            next(iter(raw_tokens)).lower() if len(raw_tokens) >= 2 else ""
        )
        match_people_by_initial(
            self.all_known_people,
            self.all_known_surnames,
            title_prefix,
            first_given,
            last_initial,
            add_fn,
        )

    def _find_probable_choices(self, token: str, existing: List[str]) -> List[str]:
        """Recherche les correspondances probables dans le catalogue du dossier."""
        choices: List[str] = list(dict.fromkeys(existing))
        if len(choices) == 1:
            return choices
        seen_low: Set[str] = {c.lower() for c in choices}

        def _add(val: str) -> None:
            """Ajoute un choix unique distinct du jeton."""
            clean_v: str = val.strip()
            if (
                clean_v
                and clean_v.lower() not in seen_low
                and clean_v.lower() != token.lower()
            ):
                seen_low.add(clean_v.lower())
                choices.append(clean_v)

        loc_tokens = {
            "[LIEU_MASQUE]",
            "[ADRESSE_MASQUEE]",
            "[ETABLISSEMENT_LIEU_MASQUE]",
        }
        if token == "[DATE_MASQUEE]" or token.startswith("[JOUR_MOIS_MASQUES]/"):
            for d_val in self.known_dates:
                _add(d_val)
            return choices[:25]
        if token in loc_tokens:
            for loc_val in self.known_locations:
                _add(loc_val)
            return choices[:25]
        self._append_people_choices(token, _add)
        return choices[:25]

    @staticmethod
    def _looks_like_anonymized_doc_ref(ref_str: str) -> bool:
        """Indique si une référence documentaire contient des marqueurs anonymisés."""
        return looks_like_anonymized_doc_ref(ref_str)

    def _scan_docs_aliases_and_children(
        self, text: str, record_fn: Callable[..., None]
    ) -> None:
        """Détecte les références de pièces, alias connus et prénoms fratrie."""
        for m in self.DOC_REF_RE.finditer(text):
            doc_tok: str = m.group(0).strip()
            norm_doc: str = doc_tok.lower()
            doc_cands = (
                self.doc_ref_to_candidates.get(norm_doc)
                or self.doc_ref_to_candidates.get(norm_doc.replace("\\", "/"))
                or []
            )
            if doc_cands or self._looks_like_anonymized_doc_ref(doc_tok):
                record_fn(doc_tok, m.start(), doc_cands, "Référence document", False)
        for alias, cands in sorted(
            self.alias_to_candidates.items(), key=lambda x: -len(x[0])
        ):
            pat = rf"(?<![A-Za-zÀ-ÿ0-9]){re.escape(alias)}(?![A-Za-zÀ-ÿ0-9])"
            for m in re.compile(pat).finditer(text):
                record_fn(m.group(0), m.start(), cands, "Correspondance connue")
        for first_n, full_n in sorted(
            self.known_children_first_names.items(), key=lambda x: -len(x[0])
        ):
            pat_c = (
                rf"\b{re.escape(first_n)}"
                r"(?=\s*\((?:\d+\s*ans|classe|frère|cad|aîné))"
            )
            for m in re.compile(pat_c).finditer(text):
                record_fn(
                    m.group(0),
                    m.start(),
                    [(full_n, "Famille / Fratrie")],
                    "Famille / Fratrie",
                )

    def _scan_text_patterns(
        self,
        text: str,
        found: Dict[str, Dict[str, Any]],
        record_fn: Callable[..., None],
    ) -> None:
        """Parcourt les motifs connus (documents, alias, fratrie, jetons, initiales)."""
        self._scan_docs_aliases_and_children(text, record_fn)
        no_lookup = {"[ADRESSE_MASQUEE]", "[ETABLISSEMENT_LIEU_MASQUE]"}
        for m in self.GENERIC_TOKEN_RE.finditer(text):
            tok: str = m.group(0)
            if tok not in found:
                cands_tok = (
                    [] if tok in no_lookup else self.token_to_candidates.get(tok, [])
                )
                record_fn(
                    tok,
                    m.start(),
                    cands_tok,
                    "Masque générique",
                    not tok.startswith("["),
                )
        for rx_pattern, hint in (
            (self.TITLE_INITIAL_RE, "Titre + Initiale"),
            (self.INITIAL_PAIR_RE, "Initiale non référencée"),
        ):
            for m in rx_pattern.finditer(text):
                tok = m.group(0).strip()
                if tok not in found and not any(tok in k for k in found):
                    record_fn(
                        tok, m.start(), self.token_to_candidates.get(tok, []), hint
                    )

    def analyze_text(self, text: str) -> List[Dict[str, Any]]:
        """Détecte les termes anonymisés et propose leurs correspondances."""
        found: Dict[str, Dict[str, Any]] = {}

        def _record(
            token: str,
            pos: int,
            cands: List[Tuple[str, str]],
            status_hint: str,
            search_people: bool = True,
        ) -> None:
            """Enregistre ou incrémente une occurrence détectée."""
            if token in found:
                found[token]["count"] = int(found[token]["count"]) + 1
                return
            raw_alts: List[str] = [c for c, _ in cands]
            all_choices: List[str] = (
                self._find_probable_choices(token, raw_alts)
                if search_people
                else list(dict.fromkeys(raw_alts))
            )
            found[token] = build_proposal_entry(
                text, token, pos, cands, status_hint, all_choices
            )

        self._scan_text_patterns(text, found, _record)
        return sorted(
            found.values(), key=lambda it: (-int(it["count"]), str(it["token"]).lower())
        )

    @staticmethod
    def apply_replacements_to_text(text: str, proposals: List[Dict[str, Any]]) -> str:
        """Délègue la substitution sécurisée par sentinelles à TextAnonymizer."""
        return _LibDocumentDeanonymizer.apply_replacements_to_text(text, proposals)

    @classmethod
    def export_deanonymized_file(
        cls, source_path: str, out_dir: str, proposals: List[Dict[str, Any]]
    ) -> str:
        """Exporte un fichier désanonymisé suffixé '_nominatif'."""
        return DeanonFileIO.export_deanonymized_file(
            source_path, out_dir, proposals, cls.apply_replacements_to_text
        )
