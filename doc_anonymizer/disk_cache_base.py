# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Socle commun de signature et d'écriture atomique des caches disque."""

import json
import os
from typing import Any, Dict, Iterable, List, Optional
from doc_anonymizer.text_utils import DocumentTextUtils


class JsonDiskCacheStore:
    """Primitives partagées de signature de fichiers et persistance JSON atomique."""

    @staticmethod
    def file_stat_tuple(file_path: str) -> Optional[List[Any]]:
        """Retourne [chemin_canonique, taille, mtime_ns] si le fichier existe."""
        if not file_path or not os.path.isfile(file_path):
            return None
        try:
            real_p: str = os.path.realpath(file_path)
            st = os.stat(real_p)
            return [real_p, int(st.st_size), int(st.st_mtime_ns)]
        except OSError:
            return None

    @classmethod
    def compute_files_signature(cls, file_paths: Iterable[str]) -> List[List[Any]]:
        """Calcule la signature triée [chemin_canonique, taille, mtime_ns]."""
        sig: List[List[Any]] = list()
        seen: set[str] = set()
        for fp in sorted(file_paths):
            if not fp:
                continue
            norm_k: str = os.path.normcase(os.path.realpath(fp))
            if norm_k in seen:
                continue
            seen.add(norm_k)
            entry = cls.file_stat_tuple(fp)
            if entry is not None:
                sig.append(entry)
        return sig

    @staticmethod
    def read_json_dict(cache_path: str) -> Dict[str, Any]:
        """Charge un fichier JSON dictionnaire ou retourne un dictionnaire vide."""
        if not cache_path or not os.path.isfile(cache_path):
            return {}
        try:
            with open(cache_path, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
            return payload if isinstance(payload, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    @staticmethod
    def write_json_atomic(
        cache_path: str, payload: Any, indent: Optional[int] = None
    ) -> bool:
        """Écrit atomiquement un payload JSON si le dossier parent racine existe."""
        if not cache_path:
            return False
        parent_dir: str = os.path.dirname(os.path.abspath(cache_path))
        if not os.path.isdir(os.path.dirname(parent_dir)):
            return False
        try:
            os.makedirs(parent_dir, exist_ok=True)
            serialized: str = json.dumps(payload, ensure_ascii=False, indent=indent)
            DocumentTextUtils.atomic_write_text(cache_path, serialized)
            return True
        except OSError:
            return False

    @classmethod
    def load_valid_entry(
        cls, cache_path: str, sig_key: str, expected_sig: Any, data_key: str
    ) -> Optional[Any]:
        """Retourne payload[data_key] si payload[sig_key] == expected_sig."""
        if not expected_sig:
            return None
        payload = cls.read_json_dict(cache_path)
        if payload.get(sig_key) == expected_sig and data_key in payload:
            return payload[data_key]
        return None
