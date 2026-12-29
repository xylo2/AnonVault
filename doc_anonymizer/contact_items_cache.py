# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Cache disque des fiches contacts consolidées pour l'étape 2."""

import hashlib
import json
import os
from typing import Any, Dict, List, Optional
from doc_anonymizer.contact_discovery_loader import ContactLiveDiscoveryLoader
from doc_anonymizer.text_utils import DocumentTextUtils


class ContactItemsDiskCache:
    """Persiste les fiches contacts tant que les sources et règles sont inchangées."""

    CACHE_FILENAME: str = ".contacts_items_cache.json"

    @classmethod
    def _cache_file_path(cls, paths: Dict[str, str]) -> str:
        """Retourne le chemin absolu canonique du fichier de cache disque."""
        ws_root: str = paths.get("workspace_root") or os.path.dirname(
            paths["contacts_dir"]
        )
        return os.path.join(os.path.realpath(ws_root), "audits", cls.CACHE_FILENAME)

    @staticmethod
    def _stat_token(file_path: str) -> str:
        """Retourne une empreinte taille+mtime_ns d'un fichier s'il existe."""
        if not file_path or not os.path.isfile(file_path):
            return ""
        try:
            real_p: str = os.path.realpath(file_path)
            st = os.stat(real_p)
            return f"{real_p}|{st.st_size}|{st.st_mtime_ns}"
        except OSError:
            return ""

    @classmethod
    def compute_signature(
        cls, paths: Dict[str, str], active_catalogs: List[str]
    ) -> str:
        """Calcule l'empreinte SHA-256 des sources, carnets et règles du dossier."""
        digest = hashlib.sha256()
        c_dir: str = paths.get("contacts_dir", "")
        ws_root: str = paths.get("workspace_root") or os.path.dirname(c_dir)
        audits_dir: str = os.path.join(ws_root, "audits")
        watched: List[str] = [
            paths.get("mapping_file", ""),
            paths.get("contacts_file", ""),
            paths.get("discovered_contacts_file")
            or os.path.join(c_dir, "discovered_email_contacts.txt"),
            paths.get("discovered_chats_file")
            or os.path.join(c_dir, "discovered_chat_contacts.txt"),
            paths.get("manual_contacts_file")
            or os.path.join(c_dir, "contacts_manuels.txt"),
            os.path.join(c_dir, "contacts_overrides.json"),
            os.path.join(c_dir, "whitelist_contacts.json"),
            os.path.join(audits_dir, ".sms_numbers_cache.json"),
            os.path.join(audits_dir, ".chats_filter_cache.json"),
        ]
        watched.extend(sorted(active_catalogs))
        watched.extend(
            sorted(ContactLiveDiscoveryLoader.list_workspace_source_files(paths))
        )
        for fp in watched:
            tok: str = cls._stat_token(fp)
            if tok:
                digest.update(tok.encode("utf-8"))
        return digest.hexdigest()

    @classmethod
    def load(
        cls,
        paths: Dict[str, str],
        signature: str,
        decisions: Dict[str, str],
    ) -> Optional[List[Dict[str, Any]]]:
        """Recharge les fiches contacts si la signature correspond, sinon None."""
        cp: str = cls._cache_file_path(paths)
        if not os.path.isfile(cp):
            return None
        try:
            with open(cp, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict) or payload.get("signature") != signature:
            return None
        raw_items = payload.get("items")
        if not isinstance(raw_items, list):
            return None
        items: List[Dict[str, Any]] = [
            dict(it) for it in raw_items if isinstance(it, dict)
        ]
        ContactLiveDiscoveryLoader.apply_decisions_to_items(paths, items, decisions)
        return items

    @classmethod
    def save(
        cls,
        paths: Dict[str, str],
        signature: str,
        items: List[Dict[str, Any]],
    ) -> None:
        """Sauvegarde atomiquement les fiches contacts et leur signature."""
        cp: str = cls._cache_file_path(paths)
        parent_dir: str = os.path.dirname(cp)
        if not os.path.isdir(os.path.dirname(parent_dir)):
            return
        try:
            os.makedirs(parent_dir, exist_ok=True)
            payload: Dict[str, Any] = {"signature": signature, "items": items}
            DocumentTextUtils.atomic_write_text(
                cp, json.dumps(payload, ensure_ascii=False)
            )
        except OSError:
            pass
