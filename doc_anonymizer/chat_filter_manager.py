# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Détection, inspection et filtrage des messageries et courriels (Étape 4)."""

import json
import os
import shutil
from typing import Any, Dict, List, Optional, Set
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class ChatFilterManager:
    """Détecte les messageries et courriels, gère un cache et filtre les fils."""

    def __init__(self, paths: Dict[str, str], importer: ContactCatalogImporter) -> None:
        """Initialise le gestionnaire de filtres de messageries et courriels."""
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
        """Vérifie si un fichier est un export de messagerie (hors archives mail)."""
        if EmailArchiveIndexCache.is_email_archive(file_path):
            return False
        return DocumentExtractor.inspect_chat_file(file_path) is not None

    @staticmethod
    def is_messaging_or_email_file(file_path: str) -> bool:
        """Indique si un fichier est une messagerie instantanée ou une archive mail."""
        return ChatFilterManager.is_chat_export_file(
            file_path
        ) or EmailArchiveIndexCache.is_email_archive(file_path)

    @staticmethod
    def _inspect_chat_metadata(file_path: str) -> Dict[str, Any]:
        """Extrait plateforme, titre, participants et volume via DocumentExtractor."""
        meta = DocumentExtractor.inspect_chat_file(file_path)
        if meta is not None:
            return meta
        stem, _ = os.path.splitext(os.path.basename(file_path))
        return {"platform": "Messagerie", "title": stem, "participants": [], "count": 0}

    def find_all_chat_files(self) -> List[str]:
        """Liste tous les exports de messageries et courriels (internes et liés)."""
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
                    if norm_k not in seen and self.is_messaging_or_email_file(fp):
                        seen.add(norm_k)
                        found.append(fp)
        ws_root: str = os.path.dirname(os.path.abspath(self.audits_dir))
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
        for fp in linked_files:
            norm_k = os.path.normcase(fp)
            if norm_k not in seen and self.is_messaging_or_email_file(fp):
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
        """Calcule la signature [chemin, taille, mtime_ns] des sources messagerie."""
        sig: List[List[Any]] = []
        for fp in sorted(chat_files):
            try:
                st = os.stat(fp)
                sig.append([os.path.abspath(fp), int(st.st_size), int(st.st_mtime_ns)])
            except OSError:
                continue
        return sig

    def _load_whitelist_json(self, filename: str) -> Optional[Set[str]]:
        """Charge un fichier JSON de titres/sujets autorisés normalisés."""
        wl_file: str = os.path.join(self.paths["contacts_dir"], filename)
        if not os.path.isfile(wl_file):
            return None
        try:
            with open(wl_file, "r", encoding="utf-8") as f_wc:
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

    def _load_allowed_emails_from_step2(self) -> Optional[Set[str]]:
        """Retourne les e-mails retenus à l'étape 2, ou None si aucun filtre actif."""
        wl_c: str = os.path.join(self.paths["contacts_dir"], "whitelist_contacts.json")
        if not os.path.isfile(wl_c):
            return None
        allowed: Set[str] = set()
        try:
            with open(wl_c, "r", encoding="utf-8") as f_w:
                data = json.load(f_w)
            if isinstance(data, list):
                for entry in data:
                    val: str = str(entry or "").strip().lower()
                    if "@" in val:
                        allowed.add(DocumentTextUtils.normalize_identifier(val))
        except (OSError, json.JSONDecodeError):
            return None
        return allowed if allowed else None

    def _build_raw_items(self, chat_files: List[str]) -> List[Dict[str, Any]]:
        """Construit les entrées brutes pour chats instantanés et fils e-mails."""
        ws_root: str = os.path.dirname(os.path.abspath(self.audits_dir))
        mail_files = [
            fp for fp in chat_files if EmailArchiveIndexCache.is_email_archive(fp)
        ]
        mail_metas = EmailArchiveIndexCache.inspect_many_cached(ws_root, mail_files)
        items: List[Dict[str, Any]] = []
        for fp in chat_files:
            norm_k: str = os.path.normpath(fp)
            if fp in mail_metas:
                for th in mail_metas[fp].get("threads", []):
                    parts = list(th.get("participants", []))
                    title_e: str = str(th.get("title") or "(Sans objet)")
                    cnt_e: int = int(th.get("count", 0))
                    items.append(
                        {
                            "file_path": norm_k,
                            "path": norm_k,
                            "platform": "Email",
                            "title": title_e,
                            "conversation": title_e,
                            "participants": parts,
                            "emails": list(th.get("emails", [])),
                            "participants_display": ", ".join(parts)
                            if parts
                            else "Correspondants non nommés",
                            "count": cnt_e,
                            "messages_count": cnt_e,
                            "selected": True,
                        }
                    )
                continue
            meta = self._inspect_chat_metadata(fp)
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
                    "participants_display": ", ".join(parts_c)
                    if parts_c
                    else "Interlocuteurs non nommés",
                    "count": cnt_c,
                    "messages_count": cnt_c,
                    "selected": True,
                }
            )
        items.sort(key=lambda it: (-int(it["count"]), str(it["conversation"]).lower()))
        return items

    def _apply_filters_and_decisions(
        self, raw_items: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Filtre les fils e-mails selon l'étape 2 et applique les sélections."""
        chat_titles = self._load_whitelist_json("whitelist_chats.json")
        mail_subjects = self._load_whitelist_json("whitelist_email_subjects.json")
        allowed_emails = self._load_allowed_emails_from_step2()
        result: List[Dict[str, Any]] = []
        for entry in raw_items:
            if not isinstance(entry, dict):
                continue
            is_mail: bool = str(entry.get("platform") or "") == "Email"
            if is_mail and allowed_emails is not None:
                th_mails = {str(m).lower() for m in entry.get("emails", [])}
                if th_mails and not (th_mails & allowed_emails):
                    continue
            norm_t: str = DocumentTextUtils.normalize_word(
                str(entry.get("conversation") or entry.get("title") or "")
            )
            wl_set = mail_subjects if is_mail else chat_titles
            is_kept: bool = (norm_t in wl_set) if wl_set is not None else True
            result.append({**entry, "selected": is_kept})
        return result

    def load_conversation_filter_items(self) -> List[Dict[str, Any]]:
        """Charge les conversations et fils e-mails depuis le cache ou le disque."""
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
                    return self._apply_filters_and_decisions(cached["metas"])
            except (OSError, json.JSONDecodeError):
                pass
        raw_items = self._build_raw_items(chat_files)
        try:
            os.makedirs(self.audits_dir, exist_ok=True)
            DocumentTextUtils.atomic_write_text(
                self.cache_file,
                json.dumps(
                    {"signature": sig, "metas": raw_items}, ensure_ascii=False, indent=2
                ),
            )
        except OSError:
            pass
        return self._apply_filters_and_decisions(raw_items)

    def build_chat_filter_items(self) -> List[Dict[str, Any]]:
        """Alias vers load_conversation_filter_items."""
        return self.load_conversation_filter_items()

    def save_conversation_filter_selection(self, items: List[Dict[str, Any]]) -> int:
        """Sauvegarde les chats et fils e-mails sélectionnés en JSON."""
        kept_chats: List[str] = []
        kept_mails: List[str] = []
        seen_c: Set[str] = set()
        seen_m: Set[str] = set()
        for it in items:
            if not it.get("selected"):
                continue
            title: str = str(it.get("conversation") or it.get("title") or "").strip()
            norm_t: str = DocumentTextUtils.normalize_word(title)
            if not title or not norm_t:
                continue
            if str(it.get("platform") or "") == "Email":
                if norm_t not in seen_m:
                    seen_m.add(norm_t)
                    kept_mails.append(title)
            elif norm_t not in seen_c:
                seen_c.add(norm_t)
                kept_chats.append(title)
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        DocumentTextUtils.atomic_write_text(
            os.path.join(self.paths["contacts_dir"], "whitelist_chats.json"),
            json.dumps(kept_chats, ensure_ascii=False, indent=2),
        )
        DocumentTextUtils.atomic_write_text(
            os.path.join(self.paths["contacts_dir"], "whitelist_email_subjects.json"),
            json.dumps(kept_mails, ensure_ascii=False, indent=2),
        )
        return len(kept_chats) + len(kept_mails)

    def save_conversation_selection(self, items: List[Dict[str, Any]]) -> int:
        """Alias vers save_conversation_filter_selection."""
        return self.save_conversation_filter_selection(items)
