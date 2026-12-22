# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Régénération des exports SMS (.xml) et messageries purgés des contacts écartés."""

import json
import os
from typing import Any, List, Optional, Set
import xml.etree.ElementTree as ET
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.extraction_helpers import ExtractionFilterLoader
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class FilteredExportsBuilder:
    """Régénère dans filtered_exports/ des exports SMS/Chats sans entrées écartées."""

    def __init__(
        self, config: PipelineConfig, output_dir: Optional[str] = None
    ) -> None:
        """Initialise le constructeur avec la configuration du pipeline."""
        self.config: PipelineConfig = config
        ws_root: str = os.path.dirname(os.path.abspath(config.config_path))
        self.output_dir: str = os.path.abspath(
            output_dir or os.path.join(ws_root, "filtered_exports")
        )
        self.filter_loader: ExtractionFilterLoader = ExtractionFilterLoader(config)

    def _load_whitelist_sets(
        self,
    ) -> tuple[
        Optional[Set[str]], Optional[Set[str]], Optional[Set[str]], Optional[Set[str]]
    ]:
        """
        Charge (phones, emails, names, chat_titles) autorisés ou None si non filtré.
        """
        contacts_dir: str = os.path.dirname(os.path.abspath(self.config.contacts_file))
        wl_contacts: str = os.path.join(contacts_dir, "whitelist_contacts.json")
        allowed_titles: Optional[Set[str]] = (
            self.filter_loader.load_allowed_chat_titles()
        )
        if not os.path.isfile(wl_contacts):
            return None, None, None, allowed_titles
        phones: Set[str] = set()
        emails: Set[str] = set()
        names: Set[str] = set()
        try:
            with open(wl_contacts, "r", encoding="utf-8") as f_w:
                raw_list = json.load(f_w)
            if isinstance(raw_list, list):
                for entry in raw_list:
                    val: str = str(entry or "").strip()
                    if not val:
                        continue
                    if "@" in val:
                        emails.add(DocumentTextUtils.normalize_identifier(val))
                    elif ph := ExtractionFilterLoader.normalize_any_phone(val):
                        phones.add(ph)
                    elif len(nw := DocumentTextUtils.normalize_word(val)) >= 2:
                        names.add(nw)
        except (OSError, json.JSONDecodeError):
            pass
        return phones, emails, names, allowed_titles

    def _collect_source_files(self) -> List[str]:
        """Recense les sources internes et référencées du dossier actif."""
        found: List[str] = []
        seen: Set[str] = set()
        if os.path.isdir(self.config.sources_dir):
            for root_p, dirs, files in os.walk(self.config.sources_dir):
                dirs[:] = [
                    d
                    for d in sorted(dirs)
                    if d not in self.config.ignored_dirs and not d.startswith(".")
                ]
                for fn in sorted(files):
                    if not fn.startswith("."):
                        fp: str = os.path.normpath(os.path.join(root_p, fn))
                        nk: str = os.path.normcase(fp)
                        if nk not in seen:
                            seen.add(nk)
                            found.append(fp)
        ws_root: str = os.path.dirname(os.path.abspath(self.config.config_path))
        linked, _ = LinkedSourcesManager(ws_root).expand_linked_files(
            self.config.ignored_dirs
        )
        for fp in linked:
            nk = os.path.normcase(fp)
            if nk not in seen:
                seen.add(nk)
                found.append(fp)
        return found

    @staticmethod
    def _is_identity_allowed(
        raw_name: str,
        raw_email: str,
        allowed_emails: Optional[Set[str]],
        allowed_names: Optional[Set[str]],
    ) -> bool:
        """Indique si un expéditeur/participant est autorisé par la liste blanche."""
        if allowed_emails is None and allowed_names is None:
            return True
        if raw_email and allowed_emails is not None:
            if DocumentTextUtils.normalize_identifier(raw_email) in allowed_emails:
                return True
        if raw_name and allowed_names is not None:
            norm_n: str = DocumentTextUtils.normalize_word(raw_name)
            if norm_n in allowed_names:
                return True
            if any(
                norm_n in allowed or allowed in norm_n
                for allowed in allowed_names
                if len(allowed) >= 4
            ):
                return True
        return False

    def _export_filtered_sms_xml(
        self, src_xml: str, allowed_phones: Optional[Set[str]]
    ) -> Optional[str]:
        """Régénère un export SMS XML sans les numéros mis de côté."""
        try:
            with open(src_xml, "r", encoding="utf-8", errors="ignore") as f_in:
                raw_xml: str = f_in.read()
            root: ET.Element = DocumentTextUtils.safe_parse_xml_fromstring(raw_xml)
        except Exception:
            return None
        if root.tag.lower() != "smses":
            return None
        kept_nodes: List[ET.Element] = []
        for child in list(root):
            addr: str = child.attrib.get("address", "")
            addrs: List[str] = DocumentTextUtils.split_sms_addresses(addr)
            norm_addrs: List[str] = [
                ExtractionFilterLoader.normalize_any_phone(a) or a for a in addrs
            ]
            is_ok: bool = allowed_phones is None or any(
                na in allowed_phones for na in norm_addrs if na
            )
            if is_ok:
                kept_nodes.append(child)
            else:
                root.remove(child)
        if not kept_nodes:
            return None
        root.set("count", str(len(kept_nodes)))
        out_dir: str = os.path.join(self.output_dir, "SMS")
        os.makedirs(out_dir, exist_ok=True)
        out_path: str = os.path.join(out_dir, os.path.basename(src_xml))
        xml_body: str = ET.tostring(root, encoding="unicode")
        DocumentTextUtils.atomic_write_text(
            out_path, f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_body}\n'
        )
        return out_path

    def _filter_json_chat_payload(
        self,
        data: Any,
        allowed_emails: Optional[Set[str]],
        allowed_names: Optional[Set[str]],
    ) -> tuple[Any, int]:
        """Filtre les messages JSON (Google Chat, Messenger, Teams, Signal)."""
        if isinstance(data, dict) and isinstance(data.get("messages"), list):
            kept_msgs: List[Any] = []
            for msg in data["messages"]:
                if not isinstance(msg, dict):
                    continue
                creator = (
                    msg.get("creator") if isinstance(msg.get("creator"), dict) else {}
                )
                sender: str = str(
                    msg.get("sender_name")
                    or msg.get("sourceName")
                    or msg.get("author")
                    or creator.get("name")
                    or ""
                ).strip()
                mail: str = str(msg.get("email") or creator.get("email") or "").strip()
                if self._is_identity_allowed(
                    sender, mail, allowed_emails, allowed_names
                ):
                    kept_msgs.append(msg)
            return {**data, "messages": kept_msgs}, len(kept_msgs)
        if isinstance(data, list):
            kept_list: List[Any] = []
            for item in data:
                if not isinstance(item, dict):
                    continue
                from_u = (
                    (item.get("from") or {}).get("user")
                    if isinstance(item.get("from"), dict)
                    else {}
                )
                sender = str(
                    item.get("imdisplayname") or (from_u or {}).get("displayName") or ""
                ).strip()
                mail = str((from_u or {}).get("userPrincipalName") or "").strip()
                if self._is_identity_allowed(
                    sender, mail, allowed_emails, allowed_names
                ):
                    kept_list.append(item)
            return kept_list, len(kept_list)
        return data, 0

    def _export_filtered_chat(
        self,
        src_chat: str,
        allowed_emails: Optional[Set[str]],
        allowed_names: Optional[Set[str]],
        allowed_titles: Optional[Set[str]],
    ) -> Optional[str]:
        """Régénère un export de messagerie (JSON, WhatsApp .txt, VTT) filtré."""
        meta = DocumentExtractor.inspect_chat_file(src_chat)
        if meta is None:
            return None
        if allowed_titles is not None:
            norm_t: str = DocumentTextUtils.normalize_word(str(meta.get("title") or ""))
            if norm_t not in allowed_titles:
                return None
        ext: str = os.path.splitext(src_chat)[-1].lower()
        out_dir: str = os.path.join(self.output_dir, "Chats")
        out_path: str = os.path.join(out_dir, os.path.basename(src_chat))
        if ext == ".json":
            try:
                with open(src_chat, "r", encoding="utf-8", errors="ignore") as f_js:
                    payload = json.load(f_js)
                filtered_data, count = self._filter_json_chat_payload(
                    payload, allowed_emails, allowed_names
                )
                if count == 0:
                    return None
                os.makedirs(out_dir, exist_ok=True)
                DocumentTextUtils.atomic_write_text(
                    out_path, json.dumps(filtered_data, ensure_ascii=False, indent=2)
                )
                return out_path
            except (OSError, json.JSONDecodeError):
                return None
        res = DocumentExtractor().extract_file(
            src_chat,
            allowed_emails=allowed_emails,
            allowed_chat_names=allowed_names,
            allowed_chat_titles=allowed_titles,
        )
        if not res.documents:
            return None
        os.makedirs(out_dir, exist_ok=True)
        merged: str = "\n\n".join(
            doc.content for doc in res.documents if doc.content.strip()
        )
        if not merged.strip():
            return None
        DocumentTextUtils.atomic_write_text(out_path, merged + "\n")
        return out_path

    def regenerate_all(self) -> List[str]:
        """Régénère tous les exports SMS et messageries filtrés du dossier."""
        allowed_phones, allowed_emails, allowed_names, allowed_titles = (
            self._load_whitelist_sets()
        )
        generated: List[str] = []
        for fp in self._collect_source_files():
            ext: str = os.path.splitext(fp)[-1].lower()
            if ext == ".xml":
                out_xml = self._export_filtered_sms_xml(fp, allowed_phones)
                if out_xml:
                    generated.append(out_xml)
            elif DocumentExtractor.inspect_chat_file(fp) is not None:
                out_chat = self._export_filtered_chat(
                    fp, allowed_emails, allowed_names, allowed_titles
                )
                if out_chat:
                    generated.append(out_chat)
        return generated
