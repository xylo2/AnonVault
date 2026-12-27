# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Extraction d'un échantillon chronologique des messages d'une conversation."""

import os
import re
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.text_utils import DocumentTextUtils


class ChatPreviewService:
    """Extrait les premiers et derniers messages d'un export de messagerie ou mail."""

    _MSG_LINE_RE = re.compile(
        r"^(?:\[([^\]]+)\]\s*)?(?:DE\s*:\s*)?([^:\r\n]{1,60}?)\s*:\s*(.+)$"
    )
    _HEADER_PREFIXES: Tuple[str, ...] = (
        "===",
        "---",
        "SOURCE",
        "PLATEFORME",
        "CONVERSATION",
        "PARTICIPANTS",
        "TEXTE :",
        "WHATSAPP :",
        "MESSENGER :",
        "SIGNAL :",
        "TEAMS :",
        "GOOGLE CHAT :",
        "DOCUMENT ",
    )

    @classmethod
    def _parse_messages_from_text(cls, raw_text: str) -> List[Dict[str, str]]:
        """Découpe le texte extrait d'un chat en messages horodatés structurés."""
        messages: List[Dict[str, str]] = []
        for raw_ln in (raw_text or "").splitlines():
            ln: str = raw_ln.strip()
            if not ln or ln.upper().startswith(cls._HEADER_PREFIXES):
                continue
            m = cls._MSG_LINE_RE.match(ln)
            if m:
                date_s: str = (m.group(1) or "Date non précisée").strip()
                sender_s: str = (m.group(2) or "Interlocuteur").strip()
                body_s: str = (m.group(3) or "").strip()
                messages.append({"date": date_s, "sender": sender_s, "body": body_s})
            elif messages:
                messages[-1]["body"] = f"{messages[-1]['body']}\n{ln}".strip()
            else:
                messages.append(
                    {"date": "Date non précisée", "sender": "Message", "body": ln}
                )
        return messages

    @classmethod
    def load_preview_messages(
        cls,
        file_path: str,
        sample_size: int = 5,
        subject_filter: str = "",
    ) -> Dict[str, object]:
        """Retourne les premiers et derniers messages d'un chat ou fil e-mail."""
        if not file_path or not os.path.isfile(file_path):
            return {"total": 0, "first": [], "last": []}
        try:
            subjects: Optional[Set[str]] = None
            if subject_filter and EmailArchiveIndexCache.is_email_archive(file_path):
                norm_s: str = DocumentTextUtils.normalize_word(subject_filter)
                if norm_s:
                    subjects = {norm_s}
            res = DocumentExtractor().extract_file(
                file_path, allowed_email_subjects=subjects
            )
            merged: str = "\n".join(
                DocumentTextUtils.clean_extracted_text(d.content)
                for d in res.documents
                if d.content.strip()
            )
        except Exception:
            merged = ""
        all_msgs: List[Dict[str, str]] = cls._parse_messages_from_text(merged)
        total: int = len(all_msgs)
        first_slice: List[Dict[str, str]] = all_msgs[:sample_size]
        last_slice: List[Dict[str, str]] = (
            all_msgs[-sample_size:] if total > sample_size else []
        )
        return {"total": total, "first": first_slice, "last": last_slice}
