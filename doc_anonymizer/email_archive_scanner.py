# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Indexation légère mise en cache des archives e-mails (.pst/.ost/.mbox/.eml/.msg)."""

import json
import os
import threading
from typing import Any, Callable, Dict, List, Optional
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.text_utils import DocumentTextUtils


class EmailArchiveIndexCache:
    """Met en cache disque les correspondants et fils d'archives e-mails."""

    EMAIL_EXTS = frozenset({".eml", ".mbox", ".msg", ".pst", ".ost"})
    _TLS = threading.local()

    @classmethod
    def set_progress_callback(
        cls, callback: Optional[Callable[[str, int, int], None]]
    ) -> None:
        """Définit le rappel de progression sur le thread de chargement actif."""
        cls._TLS.progress_cb = callback

    @classmethod
    def notify_progress(cls, message: str, current: int = 0, total: int = 0) -> None:
        """Notifie le rappel de progression actif s'il existe."""
        cb = getattr(cls._TLS, "progress_cb", None)
        if callable(cb):
            try:
                cb(message, current, total)
            except TypeError:
                cb(message)
            except Exception:
                pass

    @classmethod
    def is_email_archive(cls, file_path: str) -> bool:
        """Indique si le chemin désigne un fichier ou une archive e-mail."""
        if not file_path or not os.path.isfile(file_path):
            return False
        return os.path.splitext(file_path)[-1].lower() in cls.EMAIL_EXTS

    @staticmethod
    def _file_sig(file_path: str) -> List[Any]:
        """Retourne la signature [chemin_absolu, taille, mtime_ns]."""
        st = os.stat(file_path)
        return [os.path.abspath(file_path), int(st.st_size), int(st.st_mtime_ns)]

    @classmethod
    def inspect_cached(cls, workspace_root: str, file_path: str) -> Dict[str, Any]:
        """Retourne l'index {contacts, threads} depuis le cache ou DocumentExtractor."""
        empty: Dict[str, Any] = {
            "contacts": {},
            "contact_counts": {},
            "threads": [],
            "total_messages": 0,
        }
        if not cls.is_email_archive(file_path):
            return empty
        try:
            sig = cls._file_sig(file_path)
        except OSError:
            return empty
        cache_path: str = os.path.join(
            workspace_root, "audits", ".emails_index_cache.json"
        )
        cache_db: Dict[str, Any] = {}
        norm_k: str = os.path.normcase(os.path.abspath(file_path))
        if os.path.isfile(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f_in:
                    loaded = json.load(f_in)
                if isinstance(loaded, dict):
                    cache_db = loaded
            except (OSError, json.JSONDecodeError):
                cache_db = {}
        cached_entry = cache_db.get(norm_k)
        if (
            isinstance(cached_entry, dict)
            and cached_entry.get("signature") == sig
            and isinstance(cached_entry.get("meta"), dict)
            and "contact_counts" in cached_entry["meta"]
        ):
            return cached_entry["meta"]
        fname: str = os.path.basename(file_path)
        cls.notify_progress(f"Ouverture de {fname}...", 0, 0)
        inspect_fn = getattr(DocumentExtractor, "inspect_email_archive", None)
        if not callable(inspect_fn):
            return empty

        def _on_msg_count(cnt: int, tot: int = 0) -> None:
            """Relaye le compteur de messages et le pourcentage vers l'UI."""
            if tot > 0:
                pct: int = min(100, int((cnt * 100) / tot))
                lbl = f"Lecture {fname} : {cnt} / {tot} messages ({pct} %)"
            else:
                lbl = f"Lecture {fname} : {cnt} messages parcourus..."
            cls.notify_progress(lbl, cnt, tot)

        try:
            meta = inspect_fn(file_path, on_progress=_on_msg_count)
        except TypeError:
            meta = inspect_fn(file_path)
        if not isinstance(meta, dict):
            return empty
        cache_db[norm_k] = {"signature": sig, "meta": meta}
        if workspace_root and os.path.isdir(workspace_root):
            try:
                os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                DocumentTextUtils.atomic_write_text(
                    cache_path, json.dumps(cache_db, ensure_ascii=False, indent=2)
                )
            except OSError:
                pass
        return meta
