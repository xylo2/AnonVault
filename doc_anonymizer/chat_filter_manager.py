# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""
Détection, inspection et filtrage des exports de messageries via DocumentExtractor.
"""

import json
import os
import shutil
from typing import Any, Dict, List, Optional, Set
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class ChatFilterManager:
    """Détecte les exports de messageries, gère un cache et filtre les conversations."""

    def __init__(self, paths: Dict[str, str], importer: ContactCatalogImporter) -> None:
        """Initialise le gestionnaire de filtres de messageries."""
        self.paths: Dict[str, str] = paths
        self.importer: ContactCatalogImporter = importer
        self.sources_dir: str = paths["sources_dir"]
        self.chat_exports_dir: str = os.path.join(self.sources_dir, "chat_exports")
        ws_root: str = paths.get("workspace_root") or os.path.dirname(self.sources_dir)
        self.audits_dir: str = os.path.join(ws_root, "audits")
        self.cache_file: str = os.path.join(self.audits_dir, ".chats_filter_cache.json")

    def _get_cache_file_path(self) -> str:
        """Retourne le chemin vers le cache disque des conversations."""
        return self.cache_file

    @staticmethod
    def is_chat_export_file(file_path: str) -> bool:
        """Vérifie si un fichier est un export de messagerie via DocumentExtractor."""
        return DocumentExtractor.inspect_chat_file(file_path) is not None

    @staticmethod
    def _inspect_chat_metadata(file_path: str) -> Dict[str, Any]:
        """Extrait plateforme, titre, participants et volume via DocumentExtractor."""
        meta = DocumentExtractor.inspect_chat_file(file_path)
        if meta is not None:
            return meta
        stem, _ = os.path.splitext(os.path.basename(file_path))
        return {"platform": "Messagerie", "title": stem, "participants": [], "count": 0}

    def find_all_chat_files(self) -> List[str]:
        """Liste tous les exports de messageries (internes et référencés)."""
        found: List[str] = []
        seen: Set[str] = set()
        for base in (self.sources_dir, self.chat_exports_dir):
            if not os.path.isdir(base):
                continue
            for root_p, dirs, files in os.walk(base):
                dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
                for fn in sorted(files):
                    if fn.startswith("."):
                        continue
                    fp: str = os.path.normpath(os.path.join(root_p, fn))
                    norm_k: str = os.path.normcase(fp)
                    if norm_k not in seen and self.is_chat_export_file(fp):
                        seen.add(norm_k)
                        found.append(fp)
        ws_root: str = os.path.dirname(os.path.abspath(self.audits_dir))
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
        for fp in linked_files:
            norm_k = os.path.normcase(fp)
            if norm_k not in seen and self.is_chat_export_file(fp):
                seen.add(norm_k)
                found.append(fp)
        return sorted(found)

    def list_export_files(self) -> List[str]:
        """Alias vers find_all_chat_files."""
        return self.find_all_chat_files()

    def organize_chat_exports(self, move: bool = True) -> int:
        """Classe les exports de messagerie déposés dans chat_exports/."""
        if not os.path.isdir(self.sources_dir):
            return 0
        moved: int = 0
        abs_chat_dir: str = os.path.abspath(self.chat_exports_dir)
        for root_p, dirs, files in os.walk(self.sources_dir):
            if os.path.abspath(root_p).startswith(abs_chat_dir):
                continue
            dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                src_p: str = os.path.join(root_p, fn)
                if not self.is_chat_export_file(src_p):
                    continue
                os.makedirs(self.chat_exports_dir, exist_ok=True)
                dest_p: str = os.path.join(self.chat_exports_dir, fn)
                if os.path.abspath(src_p) == os.path.abspath(dest_p):
                    continue
                try:
                    shutil.move(src_p, dest_p) if move else shutil.copy2(src_p, dest_p)
                    moved += 1
                except OSError:
                    continue
        return moved

    def _compute_chat_files_signature(self, chat_files: List[str]) -> List[List[Any]]:
        """
        Calcule la signature [chemin, taille, mtime_ns] des fichiers de messagerie.
        """
        sig: List[List[Any]] = []
        for fp in sorted(chat_files):
            try:
                st = os.stat(fp)
                sig.append([os.path.abspath(fp), int(st.st_size), int(st.st_mtime_ns)])
            except OSError:
                continue
        return sig

    def _load_whitelist_titles(self) -> Optional[Set[str]]:
        """Charge les titres autorisés depuis whitelist_chats.json s'il existe."""
        wl_chat_file: str = os.path.join(
            self.paths["contacts_dir"], "whitelist_chats.json"
        )
        if not os.path.isfile(wl_chat_file):
            return None
        try:
            with open(wl_chat_file, "r", encoding="utf-8") as f_wc:
                data = json.load(f_wc)
            if isinstance(data, list):
                return {
                    DocumentTextUtils.normalize_word(str(x))
                    for x in data
                    if str(x).strip()
                }
        except (OSError, json.JSONDecodeError):
            pass
        return None

    def load_conversation_filter_items(self) -> List[Dict[str, Any]]:
        """Charge les conversations depuis le cache disque ou inspecte les fichiers."""
        existing_titles: Optional[Set[str]] = self._load_whitelist_titles()
        chat_files: List[str] = self.find_all_chat_files()
        sig: List[List[Any]] = self._compute_chat_files_signature(chat_files)

        if sig and os.path.isfile(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f_c:
                    cached = json.load(f_c)
                if (
                    isinstance(cached, dict)
                    and cached.get("signature") == sig
                    and isinstance(cached.get("metas"), list)
                ):
                    restored: List[Dict[str, Any]] = []
                    for entry in cached["metas"]:
                        if not isinstance(entry, dict):
                            continue
                        norm_t: str = DocumentTextUtils.normalize_word(
                            str(entry.get("conversation") or entry.get("title") or "")
                        )
                        is_kept: bool = (
                            (norm_t in existing_titles)
                            if existing_titles is not None
                            else True
                        )
                        restored.append({**entry, "selected": is_kept})
                    return restored
            except (OSError, json.JSONDecodeError):
                pass

        items: List[Dict[str, Any]] = []
        for fp in chat_files:
            meta = self._inspect_chat_metadata(fp)
            norm_k: str = os.path.normpath(fp)
            norm_t = DocumentTextUtils.normalize_word(str(meta["title"]))
            is_kept = (
                (norm_t in existing_titles) if existing_titles is not None else True
            )
            items.append(
                {
                    "file_path": norm_k,
                    "path": norm_k,
                    "platform": meta["platform"],
                    "title": meta["title"],
                    "conversation": meta["title"],
                    "participants": list(meta["participants"]),
                    "participants_display": ", ".join(meta["participants"])
                    if meta["participants"]
                    else "Interlocuteurs non nommés",
                    "count": int(meta["count"]),
                    "messages_count": int(meta["count"]),
                    "selected": is_kept,
                }
            )
        items.sort(key=lambda it: (-int(it["count"]), str(it["conversation"]).lower()))
        try:
            os.makedirs(self.audits_dir, exist_ok=True)
            DocumentTextUtils.atomic_write_text(
                self.cache_file,
                json.dumps(
                    {"signature": sig, "metas": items}, ensure_ascii=False, indent=2
                ),
            )
        except OSError:
            pass
        return items

    def build_chat_filter_items(self) -> List[Dict[str, Any]]:
        """Alias vers load_conversation_filter_items."""
        return self.load_conversation_filter_items()

    def save_conversation_filter_selection(self, items: List[Dict[str, Any]]) -> int:
        """Sauvegarde les titres sélectionnés dans whitelist_chats.json."""
        selected_titles: List[str] = []
        seen: Set[str] = set()
        for it in items:
            if it.get("selected"):
                title: str = str(
                    it.get("conversation") or it.get("title") or ""
                ).strip()
                norm_t: str = DocumentTextUtils.normalize_word(title)
                if title and norm_t and norm_t not in seen:
                    seen.add(norm_t)
                    selected_titles.append(title)
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        wl_chat_file: str = os.path.join(
            self.paths["contacts_dir"], "whitelist_chats.json"
        )
        DocumentTextUtils.atomic_write_text(
            wl_chat_file, json.dumps(selected_titles, ensure_ascii=False, indent=2)
        )
        return len(selected_titles)

    def save_conversation_selection(self, items: List[Dict[str, Any]]) -> int:
        """Alias vers save_conversation_filter_selection."""
        return self.save_conversation_filter_selection(items)
