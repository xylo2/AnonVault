# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Helpers d'inspection et de construction des entrées de messageries et mails."""

import os
from typing import Any, Dict, List
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache


def inspect_chat_metadata(file_path: str) -> Dict[str, Any]:
    """Extrait plateforme, titre, participants et volume via DocumentExtractor."""
    meta = DocumentExtractor.inspect_chat_file(file_path)
    if meta is not None:
        return meta
    stem, _ = os.path.splitext(os.path.basename(file_path))
    return {"platform": "Messagerie", "title": stem, "participants": [], "count": 0}


def _build_email_thread_entry(norm_k: str, th: Dict[str, Any]) -> Dict[str, Any]:
    """Construit une entrée normalisée pour un fil d'e-mails."""
    parts = list(th.get("participants", []))
    title_e: str = str(th.get("title") or "(Sans objet)")
    cnt_e: int = int(th.get("count", 0))
    return {
        "file_path": norm_k,
        "path": norm_k,
        "platform": "Email",
        "title": title_e,
        "conversation": title_e,
        "participants": parts,
        "emails": list(th.get("emails", [])),
        "participants_display": (
            ", ".join(parts) if parts else "Correspondants non nommés"
        ),
        "count": cnt_e,
        "messages_count": cnt_e,
        "selected": True,
    }


def build_raw_conversation_items(
    ws_root: str, chat_files: List[str]
) -> List[Dict[str, Any]]:
    """Construit et trie les entrées brutes pour chats instantanés et fils e-mails."""
    mail_files = [
        fp for fp in chat_files if EmailArchiveIndexCache.is_email_archive(fp)
    ]
    mail_metas = EmailArchiveIndexCache.inspect_many_cached(ws_root, mail_files)
    items: List[Dict[str, Any]] = []
    for fp in chat_files:
        norm_k: str = os.path.normpath(fp)
        if fp in mail_metas:
            for th in mail_metas[fp].get("threads", []):
                items.append(_build_email_thread_entry(norm_k, th))
            continue
        meta = inspect_chat_metadata(fp)
        parts_c = list(meta["participants"])
        cnt_c: int = int(meta["count"])
        items.append(
            {
                "file_path": norm_k,
                "path": norm_k,
                "platform": meta["platform"],
                "title": meta["title"],
                "conversation": meta["title"],
                "participants": parts_c,
                "participants_display": (
                    ", ".join(parts_c) if parts_c else "Interlocuteurs non nommés"
                ),
                "count": cnt_c,
                "messages_count": cnt_c,
                "selected": True,
            }
        )
    items.sort(key=lambda it: (-int(it["count"]), str(it["conversation"]).lower()))
    return items
