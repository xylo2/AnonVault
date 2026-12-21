# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pré-scan rapide des chats, SMS et courriels via DocumentExtractor."""

import json
import os
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.doc_extractor_bridge import (
    DocumentExtractor,
    create_document_extractor,
)
from doc_anonymizer.text_utils import DocumentTextUtils


class ChatContactPrescanner:
    """Pré-scanne rapidement input_documents/ lors de run_contacts.py."""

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
        """Charge un fichier 'Cible = Alias' en {norm_key: (cible, alias)}."""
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
                    target, alias, _ = DocumentTextUtils.resolve_contact_pair(
                        left, right
                    )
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
        cls, node: Any, names_out: Set[str], emails_out: Set[str]
    ) -> None:
        """Extrait noms et e-mails depuis les structures JSON de messagerie."""
        if isinstance(node, dict):
            for k in ("sender_name", "imdisplayname", "displayName", "author", "name"):
                val = node.get(k)
                if isinstance(val, str) and val.strip():
                    names_out.add(val.strip())
            mail_val = node.get("email")
            if isinstance(mail_val, str) and "@" in mail_val:
                emails_out.add(DocumentTextUtils.normalize_identifier(mail_val))
            for v in node.values():
                cls._collect_json_identities(v, names_out, emails_out)
        elif isinstance(node, list):
            for elem in node:
                cls._collect_json_identities(elem, names_out, emails_out)

    def _scan_file(
        self, file_path: str, chat_names: Set[str], discovered_emails: Set[str]
    ) -> None:
        """Inspecte un chat, un export SMS XML ou un courriel via DocumentExtractor."""
        ext: str = os.path.splitext(file_path)[-1].lower()
        if ext == ".xml":
            try:
                for info in self.doc_extractor.inspect_sms_xml(file_path).values():
                    if c_name := str(info.get("name") or "").strip():
                        chat_names.add(c_name)
            except Exception:
                pass
            return
        if ext == ".json":
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f_js:
                    self._collect_json_identities(
                        json.load(f_js), chat_names, discovered_emails
                    )
            except (OSError, ValueError):
                pass
        meta = DocumentExtractor.inspect_chat_file(file_path)
        if meta is not None:
            for p in meta.get("participants", []):
                if p_clean := str(p or "").strip():
                    chat_names.add(p_clean)
        if ext not in {".json", ".vtt", ".mbox", ".eml", ".msg", ".pst", ".ost"}:
            return
        try:
            res = self.doc_extractor.extract_file(file_path)
        except Exception:
            return
        for raw_m in res.discovered_emails:
            norm_m: str = DocumentTextUtils.normalize_identifier(
                next(iter(raw_m.split("|", 1)), "")
            )
            if norm_m and "@" in norm_m:
                discovered_emails.add(norm_m)
        for doc in res.documents:
            for m_sender in self.SENDER_LINE_RE.finditer(doc.content):
                if s_clean := m_sender.group(1).strip():
                    chat_names.add(s_clean)
            for m_mail in DocumentTextUtils.REGEX_EMAIL.finditer(doc.content):
                discovered_emails.add(
                    DocumentTextUtils.normalize_identifier(m_mail.group(0))
                )

    def _persist_rules(
        self, target_file: str, entries: Dict[str, Tuple[str, str]]
    ) -> None:
        """Écrit de manière atomique le fichier de règles trié."""
        sorted_vals = sorted(entries.values(), key=lambda x: next(iter(x)).lower())
        DocumentTextUtils.atomic_write_text(
            target_file, "".join(f"{k} = {v}\n" for k, v in sorted_vals)
        )

    def prescan_sources(self) -> Tuple[int, int]:
        """Parcourt sources_dir pour pré-scanner chats, SMS et courriels."""
        if not self.sources_dir or not os.path.isdir(self.sources_dir):
            return 0, 0
        chat_names: Set[str] = set()
        discovered_emails: Set[str] = set()
        for root_p, _, files in os.walk(self.sources_dir):
            for fname in sorted(files):
                self._scan_file(
                    os.path.join(root_p, fname), chat_names, discovered_emails
                )
        known = self._load_existing_rules(self.contacts_file)
        added_c = added_e = 0
        if chat_names and self.discovered_chats_file:
            ex_c = self._load_existing_rules(self.discovered_chats_file)
            idx_c: int = len(ex_c) + 1
            for raw_n in sorted(chat_names):
                if not raw_n or "@" in raw_n or raw_n.lower() in {"système", "system"}:
                    continue
                nkey: str = DocumentTextUtils.normalize_word(raw_n)
                if not nkey or len(nkey) <= 2 or nkey in known or nkey in ex_c:
                    continue
                toks: List[str] = [t for t in re.split(r"[\s_]+", raw_n) if t]
                if len(toks) >= 2 and not any(ch.isdigit() for ch in raw_n):
                    f_t, l_t = next(iter(toks)), toks[-1]
                    als: str = f"{f_t[:1].upper()}{f_t[1:]} {l_t[:1].upper()}."
                else:
                    als = f"Contact_Chat_{idx_c:03d}"
                    idx_c += 1
                ex_c[nkey] = (raw_n, als)
                added_c += 1
            if added_c > 0:
                self._persist_rules(self.discovered_chats_file, ex_c)
        if discovered_emails and self.discovered_emails_file:
            ex_e = self._load_existing_rules(self.discovered_emails_file)
            idx_e: int = len(ex_e) + 1
            for norm_m in sorted(discovered_emails):
                if (
                    norm_m
                    and "@" in norm_m
                    and norm_m not in known
                    and norm_m not in ex_e
                ):
                    ex_e[norm_m] = (norm_m, f"Contact_Mail_{idx_e:03d}")
                    idx_e += 1
                    added_e += 1
            if added_e > 0:
                self._persist_rules(self.discovered_emails_file, ex_e)
        return added_c, added_e
