# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement des listes blanches et génération des rapports d'extraction."""

import os
import re
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.contact_selection_store import ContactSelectionStore
from doc_anonymizer.text_utils import DocumentTextUtils


class ExtractionFilterLoader:
    """Charge les listes blanches de contacts/chats et normalise les numéros."""

    def __init__(self, config: PipelineConfig) -> None:
        """Initialise le chargeur de filtres avec la configuration active."""
        self.config: PipelineConfig = config

    @staticmethod
    def normalize_any_phone(raw_phone: str) -> str:
        """Normalise un numéro de téléphone FR ou international."""
        fr_norm: str = DocumentTextUtils._normalize_fr_phone(raw_phone)
        if fr_norm:
            return fr_norm
        generic: str = normalize_phone_identifier(raw_phone)
        if not generic or "@" in generic or any(ch.isalpha() for ch in generic):
            return ""
        digits_only: str = re.sub(r"\D", "", generic)
        return generic if len(digits_only) >= 4 else ""

    def has_active_whitelist(self) -> bool:
        """Indique si une sélection explicite de contacts ou numéros est active."""
        contacts_dir: str = os.path.dirname(os.path.abspath(self.config.contacts_file))
        sel_file: str = getattr(self.config, "selected_extraction_contacts_file", "")
        return ContactSelectionStore.has_active_selection(contacts_dir, sel_file)

    def load_filter_paths_list(self) -> List[str]:
        """Retourne la liste des fichiers de contacts utilisés pour le filtrage."""
        sel_file: str = getattr(self.config, "selected_extraction_contacts_file", "")
        if sel_file and os.path.exists(sel_file):
            return [sel_file, self.config.manual_contacts_file]
        return [
            self.config.contacts_file,
            self.config.discovered_contacts_file,
            self.config.discovered_chats_file,
            self.config.manual_contacts_file,
        ]

    def load_allowed_chat_names(self) -> Optional[Set[str]]:
        """Retourne les noms autorisés depuis la sélection active, ou None."""
        contacts_dir: str = os.path.dirname(os.path.abspath(self.config.contacts_file))
        _, _, allowed_names = ContactSelectionStore.resolve_allowed_sets(
            contacts_dir, self.normalize_any_phone
        )
        return allowed_names

    def _load_normalized_json_set(self, filename: str) -> Optional[Set[str]]:
        """Charge un fichier JSON de chaînes normalisées depuis contacts_dir."""
        import json

        contacts_dir: str = os.path.dirname(os.path.abspath(self.config.contacts_file))
        target_f: str = os.path.join(contacts_dir, filename)
        if not os.path.isfile(target_f):
            return None
        allowed: Set[str] = set()
        try:
            with open(target_f, "r", encoding="utf-8") as f_in:
                raw_list = json.load(f_in)
            if isinstance(raw_list, list):
                for entry in raw_list:
                    norm_v: str = DocumentTextUtils.normalize_word(str(entry))
                    if norm_v:
                        allowed.add(norm_v)
        except (OSError, json.JSONDecodeError):
            pass
        return allowed

    def load_allowed_chat_titles(self) -> Optional[Set[str]]:
        """Retourne les titres de conversations autorisés, ou None si absent."""
        return self._load_normalized_json_set("whitelist_chats.json")

    def load_allowed_email_subjects(self) -> Optional[Set[str]]:
        """Retourne les objets de fils e-mails autorisés, ou None si absent."""
        return self._load_normalized_json_set("whitelist_email_subjects.json")

    def is_chat_file_allowed_by_whitelist(
        self, file_path: str, allowed_titles: Optional[Set[str]]
    ) -> bool:
        """
        Vérifie si une conversation de chat est autorisée par whitelist_chats.json.
        """
        if allowed_titles is None:
            return True
        from doc_anonymizer.doc_extractor_bridge import DocumentExtractor

        meta = DocumentExtractor.inspect_chat_file(file_path)
        if not meta:
            return True
        norm_title: str = DocumentTextUtils.normalize_word(str(meta.get("title") or ""))
        return norm_title in allowed_titles

    def load_all_filter_contacts(self) -> Tuple[Dict[str, str], Set[str]]:
        """Charge tous les numéros et e-mails retenus pour le filtrage."""
        target_phones: Dict[str, str] = {}
        allowed_emails: Set[str] = set()
        for path in self.load_filter_paths_list():
            if not path or not os.path.exists(path):
                continue
            with open(path, "r", encoding="utf-8", errors="ignore") as f_in:
                for raw_line in f_in:
                    line: str = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    left, right = [x.strip() for x in line.split("=", 1)]
                    if not left or not right:
                        continue
                    if "@" in right and "@" not in left:
                        left, right = right, left
                    elif self.normalize_any_phone(
                        right
                    ) and not self.normalize_any_phone(left):
                        left, right = right, left
                    if "@" in left:
                        norm_m: str = DocumentTextUtils.normalize_identifier(left)
                        if norm_m:
                            allowed_emails.add(norm_m)
                    elif np := self.normalize_any_phone(left):
                        target_phones[np] = right
        contacts_dir: str = os.path.dirname(os.path.abspath(self.config.contacts_file))
        wl_phones, wl_emails, _ = ContactSelectionStore.resolve_allowed_sets(
            contacts_dir, self.normalize_any_phone
        )
        if wl_emails:
            allowed_emails.update(wl_emails)
        if wl_phones:
            for ph in wl_phones:
                target_phones.setdefault(ph, "Contact_SMS")
        return target_phones, allowed_emails


class ExtractionReportWriter:
    """Consolide et écrit les rapports finaux (numéros SMS, e-mails, anomalies)."""

    IGNORED_SUFFIXES: Tuple[str, ...] = ("chat." + "google.com", "://" + "google.com")

    def __init__(self, config: PipelineConfig) -> None:
        """Initialise le rédacteur de rapports d'extraction."""
        self.config: PipelineConfig = config

    @classmethod
    def _merge_existing_lines(
        cls, file_path: str, phones_out: Set[str], emails_out: Set[str]
    ) -> None:
        """Fusionne les entrées déjà enregistrées dans un fichier de rapport."""
        if not file_path or not os.path.exists(file_path):
            return
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f_old:
            for ln in f_old:
                s: str = ln.strip()
                if not s or s.startswith("#"):
                    continue
                if "@" in s:
                    nm: str = DocumentTextUtils.normalize_identifier(s)
                    if nm and not nm.endswith(cls.IGNORED_SUFFIXES):
                        emails_out.add(nm)
                elif np := ExtractionFilterLoader.normalize_any_phone(s):
                    phones_out.add(np)

    def _write_sorted_report(
        self,
        target_path: str,
        header: str,
        phones: Set[str],
        emails: Set[str],
        items: Set[str],
    ) -> None:
        """Fusionne l'existant et écrit un rapport trié de façon atomique."""
        if not target_path:
            return
        self._merge_existing_lines(target_path, phones, emails)
        os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
        DocumentTextUtils.atomic_write_text(
            target_path, header + "".join(f"{val}\n" for val in sorted(items))
        )

    def finalize_reports(
        self,
        discovered_phones: Set[str],
        discovered_emails: Set[str],
        warnings: List[str],
    ) -> None:
        """Écrit les rapports finaux (numéros SMS, e-mails et anomalies)."""
        clean_phones: Set[str] = set()
        clean_emails: Set[str] = set()
        for raw_p in discovered_phones:
            if "@" in raw_p:
                nm = DocumentTextUtils.normalize_identifier(raw_p)
                if nm and not nm.endswith(self.IGNORED_SUFFIXES):
                    clean_emails.add(nm)
            elif np := ExtractionFilterLoader.normalize_any_phone(raw_p):
                clean_phones.add(np)
        for raw_e in discovered_emails:
            ne = DocumentTextUtils.normalize_identifier(raw_e)
            if ne and "@" in ne and not ne.endswith(self.IGNORED_SUFFIXES):
                clean_emails.add(ne)
        self._write_sorted_report(
            self.config.all_sms_numbers_file,
            "# NUMÉROS DÉTECTÉS\n",
            clean_phones,
            clean_emails,
            clean_phones,
        )
        self._write_sorted_report(
            self.config.all_emails_file,
            "# E-MAILS DÉTECTÉS\n",
            clean_phones,
            clean_emails,
            clean_emails,
        )
        if self.config.extraction_report_file:
            os.makedirs(
                os.path.dirname(os.path.abspath(self.config.extraction_report_file)),
                exist_ok=True,
            )
            body: str = "\n".join(warnings) if warnings else "Aucune anomalie détectée."
            DocumentTextUtils.atomic_write_text(
                self.config.extraction_report_file, f"# RAPPORT D'EXTRACTION\n{body}\n"
            )
