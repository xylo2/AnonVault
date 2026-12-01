# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tri automatique, empreinte et détection des doublons/ZIP à l'étape 1."""
import hashlib
import json
import os
from typing import Any, Dict, List, Tuple
from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.sms_filter_manager import SmsFilterManager


class WorkspaceStep1Scanner:
    """Calcule l'empreinte des sources, trie les dépôts et détecte doublons et ZIP."""

    @staticmethod
    def detect_zip_files(paths: Dict[str, str]) -> List[str]:
        """Liste les archives .zip présentes dans les sources internes ou liées."""
        src_dir: str = paths["sources_dir"]
        zips: List[str] = []
        if os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                for fn in sorted(files):
                    if fn.lower().endswith(".zip") and not fn.startswith("."):
                        zips.append(os.path.join(root_p, fn))
        linked_files, _ = LinkedSourcesManager(
            paths["workspace_root"]
        ).expand_linked_files(set())
        for fp in linked_files:
            if fp.lower().endswith(".zip") and fp not in zips:
                zips.append(fp)
        return zips

    @staticmethod
    def compute_sources_signature(paths: Dict[str, str]) -> str:
        """Calcule une empreinte rapide des pièces, liens, carnets et doublons."""
        digest = hashlib.sha256()
        for tag, folder in (
            ("S", paths["sources_dir"]),
            ("C", paths.get("contacts_dir", "")),
        ):
            if not folder or not os.path.isdir(folder):
                continue
            for root_p, dirs, files in os.walk(folder):
                dirs.sort()
                for fn in sorted(files):
                    if fn.startswith("."):
                        continue
                    fp: str = os.path.join(root_p, fn)
                    try:
                        st = os.stat(fp)
                        digest.update(
                            f"{tag}|{fp}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8")
                        )
                    except OSError:
                        continue
        for tag, meta_f in (
            ("L", os.path.join(paths["workspace_root"], "linked_sources.json")),
            (
                "I",
                os.path.join(paths["workspace_root"], "audits", "ignored_duplicates.json"),
            ),
        ):
            if os.path.isfile(meta_f):
                try:
                    st_m = os.stat(meta_f)
                    digest.update(
                        f"{tag}|{st_m.st_size}|{st_m.st_mtime_ns}\n".encode("utf-8")
                    )
                except OSError:
                    pass
        linked_files, _ = LinkedSourcesManager(
            paths["workspace_root"]
        ).expand_linked_files(set())
        for fp in sorted(linked_files):
            try:
                st = os.stat(fp)
                digest.update(
                    f"R|{fp}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8")
                )
            except OSError:
                continue
        return digest.hexdigest()

    @classmethod
    def scan_workspace_step1(
        cls,
        ini_path: str,
        paths: Dict[str, str],
        force: bool = False,
    ) -> Tuple[int, int, List[Dict[str, Any]]]:
        """Trie les fichiers déposés et retourne (contacts, sms, doublons) avec cache."""
        cache_path: str = os.path.join(
            paths["workspace_root"], "audits", ".step1_scan_cache.json"
        )
        sig_before: str = cls.compute_sources_signature(paths)
        if not force and os.path.isfile(cache_path):
            try:
                with open(cache_path, "r", encoding="utf-8") as f_c:
                    cached = json.load(f_c)
                if (
                    isinstance(cached, dict)
                    and cached.get("signature") == sig_before
                    and isinstance(cached.get("duplicates"), list)
                ):
                    return 0, 0, list(cached["duplicates"])
            except (OSError, json.JSONDecodeError):
                pass
        src_dir: str = paths["sources_dir"]
        sms_dir: str = os.path.abspath(os.path.join(src_dir, "sms_exports"))
        chat_dir: str = os.path.abspath(os.path.join(src_dir, "chat_exports"))
        importer = ContactCatalogImporter(paths, ini_path)
        sms_mgr = SmsFilterManager(paths, importer)
        chat_mgr = ChatFilterManager(paths, importer)
        moved_contacts = moved_sms = 0
        if os.path.isdir(src_dir):
            for root, _, files in os.walk(src_dir):
                abs_r: str = os.path.abspath(root)
                if abs_r.startswith(sms_dir) or abs_r.startswith(chat_dir):
                    continue
                for fn in sorted(files):
                    full_p: str = os.path.join(root, fn)
                    try:
                        if ContactCatalogImporter.is_contact_catalog_file(full_p):
                            importer.import_contact_file(full_p, move_source=True)
                            moved_contacts += 1
                        elif SmsFilterManager.is_sms_backup_xml(full_p):
                            sms_mgr.import_export_file(full_p, move=True)
                            moved_sms += 1
                    except OSError:
                        continue
            chat_mgr.organize_chat_exports(move=True)
        linked_files, _ = LinkedSourcesManager(
            paths["workspace_root"]
        ).expand_linked_files(set())
        existing_in_contacts: set[str] = {
            os.path.basename(p).lower() for p in importer.list_contact_files()
        }
        for full_p in linked_files:
            try:
                if not ContactCatalogImporter.is_contact_catalog_file(full_p):
                    continue
                base_low: str = os.path.basename(full_p).lower()
                if base_low in existing_in_contacts and os.path.isfile(
                    paths["mapping_file"]
                ):
                    continue
                importer.import_contact_file(full_p, move_source=False)
                existing_in_contacts.add(base_low)
                moved_contacts += 1
            except OSError:
                continue
        dups = DuplicateFilesManager(paths).find_duplicate_items()
        sig_after: str = cls.compute_sources_signature(paths)
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            with open(cache_path, "w", encoding="utf-8") as f_out:
                json.dump(
                    {
                        "signature": sig_after,
                        "moved_contacts": moved_contacts,
                        "moved_sms": moved_sms,
                        "duplicates": dups,
                    },
                    f_out,
                    ensure_ascii=False,
                )
        except OSError:
            pass
        return moved_contacts, moved_sms, dups
