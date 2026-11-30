# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pré-scan rapide des chats, SMS et e-mails via DocumentExtractor."""

import json
import os
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.doc_extractor_bridge import (
    DocumentExtractor,
    create_document_extractor,
)
from doc_anonymizer.text_utils import DocumentTextUtils


class ChatContactPrescanner:
    """
    Pré-scanne rapidement input_documents/ (chats JSON/VTT, MBOX/EML,
    archives Outlook MSG/PST/OST, SMS XML) lors de run_contacts.py.
    """

    SENDER_LINE_RE = re.compile(
        r"^(?:\[\d{4}-\d{2}-\d{2}[^\]]*\]\s*DE\s*:\s*|\[[^\]]+\]\s*)([^\r\n(:]+)",
        re.MULTILINE,
    )

    def __init__(
        self,
        sources_dir: str,
        discovered_chats_file: str,
        discovered_emails_file: str,
        contacts_file: str = "",
        known_first_names: Optional[Set[str]] = None,
    ) -> None:
        """Initialise le pré-scanner avec DocumentExtractor sans OCR."""
        self.sources_dir: str = sources_dir
        self.discovered_chats_file: str = discovered_chats_file
        self.discovered_emails_file: str = discovered_emails_file
        self.contacts_file: str = contacts_file
        self.known_first_names: Set[str] = known_first_names or set()
        self.doc_extractor: DocumentExtractor = create_document_extractor(
            enable_ocr=False
        )

    @staticmethod
    def _load_existing_rules(file_path: str) -> Dict[str, Tuple[str, str]]:
        """Charge un fichier 'Identifiant = Alias' sous forme {norm_key: (raw_target, alias)}."""
        loaded: Dict[str, Tuple[str, str]] = {}
        if not file_path or not os.path.isfile(file_path):
            return loaded
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f_in:
                for raw_line in f_in:
                    line: str = raw_line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    left, right = line.split("=", 1)
                    target, alias, _ = DocumentTextUtils.resolve_contact_pair(left, right)
                    if not target or not alias:
                        continue
                    nkey: str = (
                        DocumentTextUtils.normalize_identifier(target)
                        if "@" in target
                        else DocumentTextUtils.normalize_word(target)
                    )
                    if nkey:
                        loaded[nkey] = (target, alias)
        except OSError:
            pass
        return loaded
    @classmethod
    def _collect_json_identities(
        cls,
        node: Any,
        names_out: Set[str],
        emails_out: Set[str],
    ) -> None:
        """Parcourt récursivement un JSON de chat pour en extraire noms et e-mails."""
        if isinstance(node, dict):
            for k in ("sender_name", "imdisplayname", "displayName", "author"):
                val = node.get(k)
                if isinstance(val, str) and val.strip():
                    names_out.add(val.strip())
            creator = node.get("creator")
            if isinstance(creator, dict):
                c_name = creator.get("name")
                c_mail = creator.get("email")
                if isinstance(c_name, str) and c_name.strip():
                    names_out.add(c_name.strip())
                if isinstance(c_mail, str) and "@" in c_mail:
                    emails_out.add(DocumentTextUtils.normalize_identifier(c_mail))
            for list_key in ("participants", "members"):
                items = node.get(list_key)
                if isinstance(items, list):
                    for item in items:
                        if isinstance(item, dict):
                            p_name = item.get("name") or item.get("displayName")
                            p_mail = item.get("email")
                            if isinstance(p_name, str) and p_name.strip():
                                names_out.add(p_name.strip())
                            if isinstance(p_mail, str) and "@" in p_mail:
                                emails_out.add(DocumentTextUtils.normalize_identifier(p_mail))
                        elif isinstance(item, str) and item.strip():
                            names_out.add(item.strip())
            for v in node.values():
                cls._collect_json_identities(v, names_out, emails_out)
        elif isinstance(node, list):
            for elem in node:
                cls._collect_json_identities(elem, names_out, emails_out)

    def _scan_with_extractor(
        self,
        file_path: str,
        chat_texts: List[str],
        discovered_emails: Set[str],
    ) -> None:
        """Extrait un fichier chat ou courriel via DocumentExtractor."""
        try:
            res = self.doc_extractor.extract_file(file_path)
        except Exception:
            return
        for raw_m in res.discovered_emails:
            clean_m: str = raw_m.split("|", 1)[0].strip()
            norm_m: str = DocumentTextUtils.normalize_identifier(clean_m)
            if norm_m and "@" in norm_m:
                discovered_emails.add(norm_m)
        for doc in res.documents:
            chat_texts.append(doc.content)
            for m_mail in DocumentTextUtils.REGEX_EMAIL.finditer(doc.content):
                discovered_emails.add(
                    DocumentTextUtils.normalize_identifier(m_mail.group(0))
                )

    def _scan_json_file(
        self,
        file_path: str,
        chat_texts: List[str],
        discovered_emails: Set[str],
    ) -> None:
        """Extrait les participants et e-mails d'un export JSON de chat."""
        self._scan_with_extractor(file_path, chat_texts, discovered_emails)
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f_in:
                payload = json.load(f_in)
        except (OSError, ValueError):
            return
        json_names: Set[str] = set()
        self._collect_json_identities(payload, json_names, discovered_emails)
        if json_names:
            synth_lines: List[str] = [
                f"[2024-01-01 00:00:00] DE : {n}" for n in sorted(json_names)
            ]
            chat_texts.append("\n".join(synth_lines))

    def _scan_sms_xml_file(
        self, file_path: str, chat_texts: List[str]
    ) -> None:
        """Extrait les noms de contacts enregistrés dans un export SMS XML."""
        try:
            tree = ET.parse(file_path)
            names: Set[str] = set()
            for elem in tree.getroot().iter():
                if elem.tag.lower() in {"sms", "mms"}:
                    c_name: str = (elem.attrib.get("contact_name") or "").strip()
                    if c_name and c_name.lower() not in {"(unknown)", "unknown", "inconnu"}:
                        names.add(c_name)
            if names:
                chat_texts.append("\n".join(f"[2024-01-01 00:00:00] DE : {n}" for n in sorted(names)))
        except (ET.ParseError, OSError):
            pass

    def _persist_chats(
        self, chat_texts: List[str], known_contacts: Dict[str, Tuple[str, str]]
    ) -> int:
        """Enregistre les nouveaux contacts détectés dans discovered_chat_contacts.txt."""
        if not chat_texts or not self.discovered_chats_file:
            return 0
        existing = self._load_existing_rules(self.discovered_chats_file)
        next_idx: int = len(existing) + 1
        added: int = 0
        for txt in chat_texts:
            for m_sender in self.SENDER_LINE_RE.finditer(txt):
                raw_name: str = m_sender.group(1).strip()
                if not raw_name or "@" in raw_name or raw_name.lower() in {"système", "system"}:
                    continue
                nkey: str = DocumentTextUtils.normalize_word(raw_name)
                if not nkey or len(nkey) <= 2 or nkey in known_contacts or nkey in existing:
                    continue
                tokens: List[str] = [t for t in re.split(r"[\s_]+", raw_name) if t]
                if len(tokens) >= 2 and not any(ch.isdigit() for ch in raw_name):
                    first_t, last_t = next(iter(tokens)), tokens[-1]
                    alias: str = f"{first_t[:1].upper()}{first_t[1:]} {last_t[:1].upper()}."
                else:
                    alias = f"Contact_Chat_{next_idx:03d}"
                    next_idx += 1
                existing[nkey] = (raw_name, alias)
                added += 1
        if added > 0:
            os.makedirs(os.path.dirname(self.discovered_chats_file), exist_ok=True)
            with open(self.discovered_chats_file, "w", encoding="utf-8") as f_out:
                for raw_t, als in sorted(existing.values(), key=lambda x: next(iter(x)).lower()):
                    f_out.write(f"{raw_t} = {als}\n")
        return added

    def _persist_emails(
        self, discovered_emails: Set[str], known_contacts: Dict[str, Tuple[str, str]]
    ) -> int:
        """Enregistre les nouveaux e-mails détectés dans discovered_email_contacts.txt."""
        if not discovered_emails or not self.discovered_emails_file:
            return 0
        existing = self._load_existing_rules(self.discovered_emails_file)
        next_idx: int = len(existing) + 1
        added: int = 0
        for norm_m in sorted(discovered_emails):
            if not norm_m or "@" not in norm_m or norm_m in known_contacts or norm_m in existing:
                continue
            existing[norm_m] = (norm_m, f"Contact_Mail_{next_idx:03d}")
            next_idx += 1
            added += 1
        if added > 0:
            os.makedirs(os.path.dirname(self.discovered_emails_file), exist_ok=True)
            with open(self.discovered_emails_file, "w", encoding="utf-8") as f_out:
                for raw_m, als in sorted(existing.values(), key=lambda x: next(iter(x)).lower()):
                    f_out.write(f"{raw_m} = {als}\n")
        return added

    def prescan_sources(self) -> Tuple[int, int]:
        """Parcourt sources_dir pour pré-scanner chats, SMS et courriels."""
        if not self.sources_dir or not os.path.isdir(self.sources_dir):
            return 0, 0
        chat_texts: List[str] = []
        discovered_emails: Set[str] = set()
        for root_p, _, files in os.walk(self.sources_dir):
            for fname in sorted(files):
                fpath: str = os.path.join(root_p, fname)
                ext: str = os.path.splitext(fname)[-1].lower()
                if ext == ".json":
                    self._scan_json_file(fpath, chat_texts, discovered_emails)
                elif ext == ".vtt" or ext in {".mbox", ".eml", ".msg", ".pst", ".ost"}:
                    self._scan_with_extractor(fpath, chat_texts, discovered_emails)
                elif ext == ".xml":
                    self._scan_sms_xml_file(fpath, chat_texts)
        known_contacts = self._load_existing_rules(self.contacts_file)
        return self._persist_chats(chat_texts, known_contacts), self._persist_emails(discovered_emails, known_contacts)
