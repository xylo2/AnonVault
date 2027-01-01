# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tri automatique et détection rapide des archives ZIP et doublons locaux."""

import hashlib
import json
import os
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.sms_filter_manager import SmsFilterManager


class WorkspaceStep1Scanner:
    """Calcule l'empreinte des dépôts locaux et trie les fichiers de l'étape 1."""

    @staticmethod
    def detect_zip_files(paths: Dict[str, str]) -> List[str]:
        """Liste les archives .zip présentes dans les sources internes ou liées."""
        src_dir: str = paths["sources_dir"]
        zips: List[str] = list()
        if os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                for fn in sorted(files):
                    if fn.lower().endswith(".zip") and not fn.startswith("."):
                        zips.append(os.path.join(root_p, fn))
        ws_root: str = paths["workspace_root"]
        for item in LinkedSourcesManager(ws_root).load_links():
            raw_p: str = str(item.get("path") or "")
            if raw_p.lower().endswith(".zip") and raw_p not in zips:
                zips.append(raw_p)
        return zips

    @staticmethod
    def _hash_local_folder(digest: Any, tag: str, folder: str) -> None:
        """Ajoute les métadonnées des fichiers d'un dossier local à l'empreinte."""
        if not folder or not os.path.isdir(folder):
            return
        for root_p, dirs, files in os.walk(folder):
            dirs.sort()
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                fp: str = os.path.join(root_p, fn)
                try:
                    st = os.stat(fp)
                    line: str = f"{tag}|{fp}|{st.st_size}|{st.st_mtime_ns}\n"
                    digest.update(line.encode("utf-8"))
                except OSError:
                    continue

    @classmethod
    def compute_sources_signature(cls, paths: Dict[str, str]) -> str:
        """Calcule une empreinte rapide sans parcourir les partages réseau."""
        digest = hashlib.sha256()
        for tag, folder in (
            ("S", paths["sources_dir"]),
            ("I_C", paths.get("input_contacts_dir", "")),
            ("C", paths.get("contacts_dir", "")),
        ):
            cls._hash_local_folder(digest, tag, folder)
        ws_root: str = paths["workspace_root"]
        for tag, meta_f in (
            ("L", os.path.join(ws_root, "linked_sources.json")),
            ("I", os.path.join(ws_root, "audits", "ignored_duplicates.json")),
        ):
            if os.path.isfile(meta_f):
                try:
                    st_m = os.stat(meta_f)
                    line: str = f"{tag}|{st_m.st_size}|{st_m.st_mtime_ns}\n"
                    digest.update(line.encode("utf-8"))
                except OSError:
                    pass
        return digest.hexdigest()

    @staticmethod
    def _sort_internal_deposits(
        src_dir: str, importer: Any, sms_mgr: Any, chat_mgr: Any
    ) -> Tuple[int, int]:
        """Classe les carnets, SMS et messageries déposés dans sources/."""
        sms_dir: str = os.path.abspath(os.path.join(src_dir, "sms_exports"))
        chat_dir: str = os.path.abspath(os.path.join(src_dir, "chat_exports"))
        moved_c = moved_s = 0
        for root, _, files in os.walk(src_dir):
            abs_r: str = os.path.abspath(root)
            if abs_r.startswith(sms_dir) or abs_r.startswith(chat_dir):
                continue
            for fn in sorted(files):
                full_p: str = os.path.join(root, fn)
                try:
                    if ContactCatalogImporter.is_contact_catalog_file(full_p):
                        importer.import_contact_file(full_p, move_source=True)
                        moved_c += 1
                    elif SmsFilterManager.is_sms_backup_xml(full_p):
                        sms_mgr.import_export_file(full_p, move=True)
                        moved_s += 1
                except OSError:
                    continue
        chat_mgr.organize_chat_exports(move=True)
        return moved_c, moved_s

    @staticmethod
    def _has_network_or_external_links(ws_root: str) -> bool:
        """Indique si des sources liées résident sur réseau ou support externe."""
        for item in LinkedSourcesManager(ws_root).load_links():
            storage: str = str(item.get("storage") or "Local").lower()
            raw_p: str = str(item.get("path") or "")
            if storage != "local" or raw_p.startswith("\\\\"):
                return True
        return False

    @staticmethod
    def _read_step1_cache(
        cache_path: str, sig_before: str
    ) -> Optional[List[Dict[str, Any]]]:
        """Lit les doublons en cache si la signature locale est inchangée."""
        if not os.path.isfile(cache_path):
            return None
        try:
            with open(cache_path, "r", encoding="utf-8") as f_c:
                cached = json.load(f_c)
            if (
                isinstance(cached, dict)
                and cached.get("signature") == sig_before
                and isinstance(cached.get("duplicates"), list)
            ):
                return list(cached["duplicates"])
        except (OSError, json.JSONDecodeError):
            pass
        return None

    @classmethod
    def scan_workspace_step1(
        cls,
        ini_path: str,
        paths: Dict[str, str],
        force: bool = False,
    ) -> Tuple[int, int, List[Dict[str, Any]]]:
        """Classe les dépôts et détecte les doublons uniquement sur disques locaux."""
        ws_root: str = paths["workspace_root"]
        cache_path: str = os.path.join(ws_root, "audits", ".step1_scan_cache.json")
        if not force:
            cached_dups = cls._read_step1_cache(
                cache_path, cls.compute_sources_signature(paths)
            )
            if cached_dups is not None:
                return 0, 0, cached_dups
        src_dir: str = paths["sources_dir"]
        importer = ContactCatalogImporter(paths, ini_path)
        sms_mgr = SmsFilterManager(paths, importer)
        chat_mgr = ChatFilterManager(paths, importer)
        moved_c, moved_s = (
            cls._sort_internal_deposits(src_dir, importer, sms_mgr, chat_mgr)
            if os.path.isdir(src_dir)
            else (0, 0)
        )
        importer.sync_active_catalog_sources()
        dups: List[Dict[str, Any]] = (
            list()
            if cls._has_network_or_external_links(ws_root)
            else DuplicateFilesManager(paths).find_duplicate_items()
        )
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f_out:
                json.dump(
                    {
                        "signature": cls.compute_sources_signature(paths),
                        "moved_contacts": moved_c,
                        "moved_sms": moved_s,
                        "duplicates": dups,
                    },
                    f_out,
                    ensure_ascii=False,
                )
        except OSError:
            pass
        return moved_c, moved_s, dups
