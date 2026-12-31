# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Cache disque des fiches contacts consolidées pour l'étape 2."""

import hashlib
import os
from typing import Any, Dict, List, Optional
from doc_anonymizer.contact_discovery_loader import ContactLiveDiscoveryLoader
from doc_anonymizer.disk_cache_base import JsonDiskCacheStore


class ContactItemsDiskCache:
    """Persiste les fiches contacts tant que les empreintes SHA-256 sont inchangées."""

    CACHE_FILENAME: str = ".contacts_items_cache.json"

    @classmethod
    def _cache_file_path(cls, paths: Dict[str, str]) -> str:
        """Retourne le chemin absolu canonique du fichier de cache disque."""
        ws_root: str = paths.get("workspace_root") or os.path.dirname(
            paths["contacts_dir"]
        )
        return os.path.join(os.path.realpath(ws_root), "audits", cls.CACHE_FILENAME)

    @classmethod
    def compute_signature(
        cls, paths: Dict[str, str], active_catalogs: List[str]
    ) -> str:
        """Calcule l'empreinte SHA-256 des sources, carnets et fusions du dossier."""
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
            os.path.join(audits_dir, ".sms_numbers_cache.json"),
            os.path.join(audits_dir, ".chats_filter_cache.json"),
        ]
        watched.extend(active_catalogs)
        watched.extend(ContactLiveDiscoveryLoader.list_workspace_source_files(paths))
        digest = hashlib.sha256()
        for entry in JsonDiskCacheStore.compute_files_signature(watched):
            rp, file_sha = entry
            digest.update(f"{rp}|{file_sha}".encode("utf-8"))
        return digest.hexdigest()

    @classmethod
    def load(
        cls,
        paths: Dict[str, str],
        signature: str,
        decisions: Dict[str, str],
    ) -> Optional[List[Dict[str, Any]]]:
        """Recharge les fiches contacts si la signature SHA-256 correspond."""
        cp: str = cls._cache_file_path(paths)
        raw_items = JsonDiskCacheStore.load_valid_entry(
            cp, "signature", signature, "items"
        )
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
        """Sauvegarde atomiquement les fiches contacts et leur signature SHA-256."""
        cp: str = cls._cache_file_path(paths)
        JsonDiskCacheStore.write_json_atomic(
            cp, {"signature": signature, "items": items}
        )
