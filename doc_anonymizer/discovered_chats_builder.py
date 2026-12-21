# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Découverte des participants de chats via DocumentExtractor."""

import os
import re
from typing import Dict, List, Set, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class DiscoveredChatContactsBuilder:
    """Alimenter output_contacts/discovered_chat_contacts.txt depuis les chats."""

    HEADER_SENDER_REGEX: re.Pattern[str] = re.compile(
        r"(?m)^(?:\[[^\]]+\]\s*DE|DE|PARTICIPANTS|WHATSAPP|MESSENGER|SIGNAL|"
        r"TEAMS|GOOGLE CHAT)\s*:\s*(.+)$"
    )
    LINE_SPEAKER_REGEX: re.Pattern[str] = re.compile(
        r"(?m)^(?:\[[^\]]+\]\s*)?([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]"
        r"[A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇéèêëàâäîïôöùûüç'\- ]{2,42})\s*:\s+"
    )

    def __init__(self, config: PipelineConfig) -> None:
        """Initialise le constructeur avec la configuration du pipeline."""
        self.config: PipelineConfig = config

    def _load_existing_rules(self, file_path: str) -> Dict[str, str]:
        """Charge les règles déjà présentes dans un fichier clé = valeur."""
        rules: Dict[str, str] = {}
        if not file_path or not os.path.exists(file_path):
            return rules
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f_in:
            for raw_line in f_in:
                line: str = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                left, right = line.split("=", 1)
                k, v = left.strip(), right.strip()
                if k and v:
                    rules[k] = v
        return rules

    def _collect_known_targets_norm(self) -> Set[str]:
        """Rassemble les cibles déjà couvertes par les autres fichiers."""
        known: Set[str] = set()
        for path in (
            self.config.contacts_file,
            self.config.discovered_contacts_file,
            self.config.manual_contacts_file,
            self.config.discovered_chats_file,
        ):
            for key in self._load_existing_rules(path):
                norm: str = SharedCoreUtils.normalize_compact_text(key)
                if norm:
                    known.add(norm)
        return known

    def _format_candidate_pair(self, raw_name: str) -> Tuple[str, str]:
        """Valide un nom extrait d'un chat et génère (Nom Complet, Alias)."""
        cleaned: str = re.sub(r"\([^)]*\)|<[^>]*>", " ", raw_name)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" -:;.,\"'[]()")
        if len(cleaned) < 4 or "@" in cleaned or any(c.isdigit() for c in cleaned):
            return "", ""
        lower_val: str = cleaned.lower()
        if lower_val.startswith(
            ("email_", "tel_", "pseudo_", "personnage_")
        ) or lower_val in {
            "inconnu",
            "moi",
            "vous",
            "systeme",
            "système",
            "conversation signal",
            "discussion whatsapp",
            "_chat",
        }:
            return "", ""
        tokens: List[str] = [t for t in cleaned.split(" ") if t]
        if not (2 <= len(tokens) <= 4) or not all(t[:1].isupper() for t in tokens):
            return "", ""
        norm_tokens: List[str] = [DocumentTextUtils.normalize_word(t) for t in tokens]
        if any(
            len(nt) < 2
            or nt in self.config.excluded_words
            or nt in self.config.masked_locations
            or nt in DocumentTextUtils.ORG_GENERIC_WORDS
            for nt in norm_tokens
        ):
            return "", ""
        if self.config.known_first_names:
            first_tok: str = next(iter(norm_tokens))
            if first_tok not in self.config.known_first_names and not any(
                p in self.config.known_first_names for p in first_tok.split("-")
            ):
                return "", ""
        return cleaned, f"{' '.join(tokens[:-1])} {tokens[-1][:1].upper()}."

    def _scan_chat_sources(self) -> Dict[str, str]:
        """Inspecte les sources chats via DocumentExtractor et les transcriptions."""
        discovered: Dict[str, str] = {}
        candidate_files: List[str] = []
        if os.path.isdir(self.config.sources_dir):
            for root_p, _, files in os.walk(self.config.sources_dir):
                for fn in sorted(files):
                    if not fn.startswith("."):
                        candidate_files.append(os.path.join(root_p, fn))
        ws_root: str = os.path.dirname(os.path.abspath(self.config.config_path))
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(
            self.config.ignored_dirs
        )
        candidate_files.extend(linked_files)
        for fp in candidate_files:
            meta = DocumentExtractor.inspect_chat_file(fp)
            if meta is None:
                continue
            for participant in meta.get("participants", []):
                target, alias = self._format_candidate_pair(str(participant or ""))
                if target and alias:
                    discovered[target] = alias
        if os.path.isdir(self.config.transcriptions_dir):
            for root_p, _, files in os.walk(self.config.transcriptions_dir):
                if os.path.basename(root_p).lower() != "chats":
                    continue
                for fn in sorted(files):
                    if fn.startswith(".") or not fn.lower().endswith(".txt"):
                        continue
                    try:
                        with open(
                            os.path.join(root_p, fn),
                            "r",
                            encoding="utf-8",
                            errors="ignore",
                        ) as f_in:
                            content: str = f_in.read()
                    except OSError:
                        continue
                    for m in self.HEADER_SENDER_REGEX.finditer(content):
                        for cand in re.split(r"[,;]+", m.group(1)):
                            t, a = self._format_candidate_pair(cand)
                            if t and a:
                                discovered[t] = a
                    for m in self.LINE_SPEAKER_REGEX.finditer(content):
                        t, a = self._format_candidate_pair(m.group(1))
                        if t and a:
                            discovered[t] = a
        return discovered

    def build_or_update(self) -> Tuple[int, int]:
        """Met à jour output_contacts/discovered_chat_contacts.txt sans doublon."""
        existing: Dict[str, str] = self._load_existing_rules(
            self.config.discovered_chats_file
        )
        known_norm: Set[str] = self._collect_known_targets_norm()
        added: int = 0
        for target, alias in sorted(self._scan_chat_sources().items()):
            norm_t: str = SharedCoreUtils.normalize_compact_text(target)
            if norm_t and norm_t not in known_norm:
                existing[target] = alias
                known_norm.add(norm_t)
                added += 1
        if added > 0 or not os.path.exists(self.config.discovered_chats_file):
            lines: List[str] = [
                "# CONTACTS DÉCOUVERTS AUTOMATIQUEMENT DANS LES CHATS\n\n",
                *(f"{k} = {existing[k]}\n" for k in sorted(existing, key=str.lower)),
            ]
            DocumentTextUtils.atomic_write_text(
                self.config.discovered_chats_file, "".join(lines)
            )
        return added, len(existing)
