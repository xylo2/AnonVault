# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Socle commun de signature SHA-256 et d'écriture atomique des caches disque."""

import hashlib
import json
import os
import threading
from typing import Any, Dict, Iterable, List, Optional
from doc_anonymizer.text_utils import DocumentTextUtils


class JsonDiskCacheStore:
    """Primitives partagées de signature SHA-256 et persistance JSON atomique."""

    _DIGEST_CACHE: Dict[str, tuple[int, int, str]] = {}
    _DIGEST_LOCK = threading.Lock()

    @classmethod
    def compute_file_sha256(cls, file_path: str, chunk_size: int = 65536) -> str:
        """Calcule ou restitue l'empreinte SHA-256 d'un fichier sur disque."""
        if not file_path or not os.path.isfile(file_path):
            return ""
        try:
            real_p: str = os.path.realpath(file_path)
            st = os.stat(real_p)
            sz: int = int(st.st_size)
            mt: int = int(st.st_mtime_ns)
        except OSError:
            return ""
        cache_k: str = os.path.normcase(real_p)
        with cls._DIGEST_LOCK:
            cached = cls._DIGEST_CACHE.get(cache_k)
            if cached is not None and cached[0] == sz and cached[1] == mt:
                return cached[2]
        hasher = hashlib.sha256()
        try:
            with open(real_p, "rb") as f_in:
                while True:
                    chunk: bytes = f_in.read(chunk_size)
                    if not chunk:
                        break
                    hasher.update(chunk)
        except OSError:
            return ""
        digest: str = hasher.hexdigest()
        with cls._DIGEST_LOCK:
            cls._DIGEST_CACHE[cache_k] = (sz, mt, digest)
        return digest

    @classmethod
    def file_sha256_tuple(cls, file_path: str) -> Optional[List[Any]]:
        """Retourne [chemin_canonique, sha256] si le fichier est lisible."""
        digest: str = cls.compute_file_sha256(file_path)
        if not digest:
            return None
        return [os.path.realpath(file_path), digest]

    @classmethod
    def file_stat_tuple(cls, file_path: str) -> Optional[List[Any]]:
        """Alias rétrocompatible retournant [chemin_canonique, sha256]."""
        return cls.file_sha256_tuple(file_path)

    @classmethod
    def compute_files_signature(cls, file_paths: Iterable[str]) -> List[List[Any]]:
        """Calcule la signature triée [chemin_canonique, sha256] des fichiers."""
        sig: List[List[Any]] = list()
        seen: set[str] = set()
        for fp in sorted(file_paths):
            if not fp:
                continue
            norm_k: str = os.path.normcase(os.path.realpath(fp))
            if norm_k in seen:
                continue
            seen.add(norm_k)
            entry = cls.file_sha256_tuple(fp)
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
