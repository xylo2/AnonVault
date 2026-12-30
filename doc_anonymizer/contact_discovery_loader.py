# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Découverte dynamique et chargement des contacts pour l'étape 2."""

import os
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.contact_catalog_parser import (
    build_person_initial_alias,
    normalize_phone_identifier,
)
from doc_anonymizer.contact_discovery_helpers import inject_email_archive_meta
from doc_anonymizer.contact_rule_files_loader import (
    inject_rule_files_entries,
    load_catalog_mapping_and_txt,
)
from doc_anonymizer.contact_selection_store import ContactSelectionStore
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager


class ContactLiveDiscoveryLoader:
    """Charge le catalogue et injecte les correspondants SMS, chats et mails."""

    @staticmethod
    def list_workspace_source_files(paths: Dict[str, str]) -> List[str]:
        """Énumère les fichiers sources internes et référencés du dossier."""
        found: List[str] = []
        seen: Set[str] = set()
        src_d: str = paths.get("sources_dir", "")
        if src_d and os.path.isdir(src_d):
            for root_p, dirs, files in os.walk(src_d):
                dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
                for fn in sorted(files):
                    if not fn.startswith("."):
                        fp: str = os.path.normpath(os.path.join(root_p, fn))
                        nk: str = os.path.normcase(fp)
                        if nk not in seen:
                            seen.add(nk)
                            found.append(fp)
        ws_root: str = paths.get("workspace_root") or os.path.dirname(
            paths["contacts_dir"]
        )
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
        for fp in linked_files:
            nk = os.path.normcase(fp)
            if nk not in seen:
                seen.add(nk)
                found.append(fp)
        return found

    @classmethod
    def inject_from_sms_and_chats(
        cls,
        paths: Dict[str, str],
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Ajoute les correspondants SMS, chats et e-mails non encore connus."""
        extractor = DocumentExtractor()
        ws_root: str = paths.get("workspace_root") or os.path.dirname(
            paths["contacts_dir"]
        )
        all_files: List[str] = cls.list_workspace_source_files(paths)
        mail_files: List[str] = [
            fp for fp in all_files if EmailArchiveIndexCache.is_email_archive(fp)
        ]
        mail_metas = EmailArchiveIndexCache.inspect_many_cached(ws_root, mail_files)
        for fp in all_files:
            ext: str = os.path.splitext(fp)[-1].lower()
            if ext == ".xml":
                cls._extract_from_sms_xml(extractor, fp, grouped, known_idents)
            elif fp in mail_metas:
                cls._inject_email_meta(mail_metas[fp], grouped, known_idents)
            else:
                cls._extract_from_chat_file(fp, grouped, known_idents)

    @staticmethod
    def _inject_email_meta(
        meta: Dict[str, Any],
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Délègue l'injection ou la fusion des correspondants e-mails."""
        inject_email_archive_meta(meta, grouped, known_idents)

    @classmethod
    def _extract_from_email_archive(
        cls,
        workspace_root: str,
        email_path: str,
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Extrait les correspondants e-mails d'une archive (.pst/.mbox/.eml/.msg)."""
        meta = EmailArchiveIndexCache.inspect_cached(workspace_root, email_path)
        cls._inject_email_meta(meta, grouped, known_idents)

    @staticmethod
    def _extract_from_sms_xml(
        extractor: DocumentExtractor,
        xml_path: str,
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Extrait les correspondants SMS ayant un contact_name valide."""
        try:
            sms_stats = extractor.inspect_sms_xml(xml_path)
        except Exception:
            return
        for raw_num, info in sms_stats.items():
            norm_num: str = normalize_phone_identifier(raw_num)
            raw_name: str = str(info.get("name") or "").strip()
            if not norm_num or not raw_name:
                continue
            if norm_num.lower() in known_idents or raw_name.lower() in known_idents:
                continue
            if any(ch.isdigit() for ch in raw_name) or len(raw_name) < 2:
                continue
            known_idents.add(norm_num.lower())
            known_idents.add(raw_name.lower())
            alias_v: str = build_person_initial_alias("", "", fallback=raw_name)
            grouped[f"disc|SMS découvert|{raw_name}|{norm_num}"] = {
                "display_name": raw_name,
                "alias": alias_v,
                "identifiers": [norm_num],
                "source_origin": "SMS découvert",
                "is_discovered": True,
                "count": int(info.get("count", 0) or 0),
            }

    @staticmethod
    def _extract_from_chat_file(
        chat_path: str,
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Extrait les participants nommés d'un export de messagerie."""
        meta = DocumentExtractor.inspect_chat_file(chat_path)
        if meta is None:
            return
        for raw_p in meta.get("participants", []):
            p_name: str = str(raw_p or "").strip()
            if not p_name or "@" in p_name or any(ch.isdigit() for ch in p_name):
                continue
            if len(p_name) < 3 or p_name.lower() in known_idents:
                continue
            known_idents.add(p_name.lower())
            alias_c: str = build_person_initial_alias("", "", fallback=p_name)
            grouped[f"disc|Chat découvert|{p_name}|{alias_c}"] = {
                "display_name": p_name,
                "alias": alias_c,
                "identifiers": [],
                "source_origin": "Chat découvert",
                "is_discovered": True,
            }

    @staticmethod
    def inject_rule_files(
        sources_spec: List[Tuple[str, str]],
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Délègue l'injection des fichiers de règles découverts et manuels."""
        inject_rule_files_entries(sources_spec, grouped, known_idents)

    @staticmethod
    def load_catalog_and_txt(
        paths: Dict[str, str],
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Délègue le chargement de mapping.json et contacts.txt."""
        load_catalog_mapping_and_txt(paths, grouped, known_idents)

    @staticmethod
    def apply_decisions_to_items(
        paths: Dict[str, str],
        merged_items: List[Dict[str, Any]],
        decisions: Dict[str, str],
    ) -> None:
        """Applique uniquement les décisions issues de contacts_decisions.json."""
        _ = paths
        for item in merged_items:
            item.setdefault("source_origin", "Carnet")
            item.setdefault("is_discovered", item["source_origin"] != "Carnet")
            disp_low: str = str(item["display_name"]).lower()
            dec: str = decisions.get(disp_low, "undecided")
            item["decision"], item["selected"] = dec, (dec != "ignore")

    @staticmethod
    def sync_selected_extraction_file(
        paths: Dict[str, str], kept_identifiers: List[str]
    ) -> None:
        """Délègue la synchronisation de selected_extraction_contacts.txt."""
        ContactSelectionStore.sync_selected_extraction_file(paths, kept_identifiers)
