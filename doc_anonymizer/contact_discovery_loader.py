# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Découverte dynamique et chargement des contacts pour l'étape 2."""

import json
import os
from typing import Any, Dict, List, Set, Tuple
from doc_anonymizer.contact_catalog_parser import (
    build_person_initial_alias,
    normalize_phone_identifier,
)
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
        """Injecte les correspondants extraits des métadonnées d'une archive mail."""
        contacts_map = meta.get("contacts")
        raw_counts = meta.get("contact_counts")
        counts_map = raw_counts if isinstance(raw_counts, dict) else {}
        if not isinstance(contacts_map, dict):
            return
        idx_mail: int = 1
        for raw_mail, raw_disp in sorted(contacts_map.items()):
            norm_m: str = str(raw_mail or "").strip().lower()
            if "@" not in norm_m or norm_m in known_idents:
                continue
            known_idents.add(norm_m)
            disp_clean: str = str(raw_disp or "").strip()
            if len(disp_clean.split()) >= 2 and not any(
                ch.isdigit() for ch in disp_clean
            ):
                alias_m: str = build_person_initial_alias("", "", fallback=disp_clean)
                display_m: str = disp_clean
            else:
                alias_m = f"Contact_Mail_{idx_mail:03d}"
                display_m = disp_clean or alias_m
                idx_mail += 1
            msg_cnt: int = int(counts_map.get(norm_m, 0) or 0)
            grouped[f"disc|Email découvert|{display_m}|{norm_m}"] = {
                "display_name": display_m,
                "alias": alias_m,
                "identifiers": [norm_m],
                "source_origin": "Email découvert",
                "is_discovered": True,
                "count": msg_cnt,
            }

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
        """Injecte les règles issues des fichiers découverts et manuels."""
        by_alias: Dict[str, Dict[str, Any]] = {
            str(e.get("alias") or "").strip().lower(): e
            for e in grouped.values()
            if str(e.get("alias") or "").strip()
        }
        for fpath, origin_lbl in sources_spec:
            if not fpath or not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f_in:
                    for raw_ln in f_in:
                        ln: str = raw_ln.strip()
                        if not ln or ln.startswith("#") or "=" not in ln:
                            continue
                        left, right = [x.lstrip("* ").strip() for x in ln.split("=", 1)]
                        if not left or not right or right.startswith("["):
                            continue
                        is_coord: bool = ("@" in left) or any(
                            ch.isdigit() for ch in left
                        )
                        norm_id: str = (
                            normalize_phone_identifier(left).lower()
                            if is_coord
                            else left.lower()
                        )
                        if norm_id in known_idents:
                            continue
                        known_idents.add(norm_id)
                        als_low: str = right.lower()
                        if als_low in by_alias:
                            target_entry = by_alias[als_low]
                            if is_coord and left not in target_entry["identifiers"]:
                                target_entry["identifiers"].append(left)
                            elif not is_coord and target_entry[
                                "display_name"
                            ].startswith("Contact_"):
                                target_entry["display_name"] = left
                            continue
                        disp: str = right if is_coord else left
                        new_entry: Dict[str, Any] = {
                            "display_name": disp,
                            "alias": right,
                            "identifiers": [left] if is_coord else [],
                            "source_origin": origin_lbl,
                            "is_discovered": True,
                        }
                        grouped[f"disc|{origin_lbl}|{disp}|{right}"] = new_entry
                        by_alias[als_low] = new_entry
            except OSError:
                pass

    @staticmethod
    def load_catalog_and_txt(
        paths: Dict[str, str],
        grouped: Dict[str, Dict[str, Any]],
        known_idents: Set[str],
    ) -> None:
        """Charge mapping.json ou contacts.txt dans grouped."""
        mapping_path, contacts_txt = paths["mapping_file"], paths["contacts_file"]
        if os.path.isfile(mapping_path):
            try:
                with open(mapping_path, "r", encoding="utf-8") as f_m:
                    mapping_data = json.load(f_m)
                if isinstance(mapping_data, dict):
                    for raw_ident, info in mapping_data.items():
                        if not isinstance(info, dict):
                            continue
                        alias: str = str(info.get("alias") or "").strip()
                        real_name: str = str(
                            info.get("real_name") or info.get("name") or alias
                        ).strip()
                        ident_str: str = str(raw_ident).lstrip("* ").strip()
                        if alias or real_name:
                            entry = grouped.setdefault(
                                f"{real_name}|{alias}",
                                {
                                    "display_name": real_name or alias,
                                    "alias": alias,
                                    "identifiers": [],
                                    "source_origin": "Carnet",
                                    "is_discovered": False,
                                },
                            )
                            known_idents.add((real_name or alias).lower())
                            if (
                                ident_str
                                and ident_str.lower() != real_name.lower()
                                and ident_str not in entry["identifiers"]
                            ):
                                entry["identifiers"].append(ident_str)
                                known_idents.add(
                                    normalize_phone_identifier(ident_str).lower()
                                )
            except (OSError, json.JSONDecodeError):
                pass
        if not grouped and os.path.isfile(contacts_txt):
            with open(contacts_txt, "r", encoding="utf-8", errors="ignore") as f_c:
                for raw_ln in f_c:
                    ln: str = raw_ln.strip()
                    if ln and not ln.startswith("#") and "=" in ln:
                        left, right = [x.lstrip("* ").strip() for x in ln.split("=", 1)]
                        if left and right:
                            is_coord: bool = ("@" in left) or any(
                                ch.isdigit() for ch in left
                            )
                            disp: str = right if is_coord else left
                            entry = grouped.setdefault(
                                disp,
                                {
                                    "display_name": disp,
                                    "alias": right,
                                    "identifiers": [],
                                    "source_origin": "Carnet",
                                    "is_discovered": False,
                                },
                            )
                            known_idents.add(disp.lower())
                            if is_coord and left not in entry["identifiers"]:
                                entry["identifiers"].append(left)
                                known_idents.add(
                                    normalize_phone_identifier(left).lower()
                                )

    @staticmethod
    def apply_decisions_to_items(
        paths: Dict[str, str],
        merged_items: List[Dict[str, Any]],
        decisions: Dict[str, str],
    ) -> None:
        """Applique les décisions tri-state et la liste blanche aux fiches contacts."""
        wl_path: str = os.path.join(paths["contacts_dir"], "whitelist_contacts.json")
        wl_set: Set[str] = set()
        has_wl_file: bool = os.path.isfile(wl_path)
        if has_wl_file:
            try:
                with open(wl_path, "r", encoding="utf-8") as f_w:
                    raw_wl = json.load(f_w)
                if isinstance(raw_wl, list):
                    wl_set = {
                        normalize_phone_identifier(str(x)).lower()
                        for x in raw_wl
                        if str(x).strip()
                    }
            except (OSError, json.JSONDecodeError):
                pass
        for item in merged_items:
            item.setdefault("source_origin", "Carnet")
            item.setdefault("is_discovered", item["source_origin"] != "Carnet")
            disp_low = str(item["display_name"]).lower()
            idents = list(item.get("identifiers", []))
            dec: str = decisions.get(disp_low, "")
            if not dec:
                if not has_wl_file or item.get("is_discovered"):
                    dec = "undecided"
                elif (
                    any(
                        normalize_phone_identifier(id_v).lower() in wl_set
                        for id_v in idents
                    )
                    or disp_low in wl_set
                ):
                    dec = "keep"
                else:
                    dec = "ignore"
            item["decision"], item["selected"] = dec, (dec != "ignore")

    @staticmethod
    def sync_selected_extraction_file(
        paths: Dict[str, str], kept_identifiers: List[str]
    ) -> None:
        """Synchronise selected_extraction_contacts.txt avec les contacts conservés."""
        alias_lookup: Dict[str, str] = {}
        if os.path.isfile(paths["mapping_file"]):
            try:
                with open(paths["mapping_file"], "r", encoding="utf-8") as f_m:
                    m_data = json.load(f_m)
                if isinstance(m_data, dict):
                    for k, v in m_data.items():
                        if isinstance(v, dict) and v.get("alias"):
                            alias_lookup[normalize_phone_identifier(str(k)).lower()] = (
                                str(v["alias"]).strip()
                            )
            except (OSError, json.JSONDecodeError):
                pass
        lines: List[str] = []
        for ident in kept_identifiers:
            cid: str = normalize_phone_identifier(ident.strip())
            if cid and ("@" in cid or any(ch.isdigit() for ch in cid)):
                alias_lbl: str = alias_lookup.get(cid.lower(), "Contact_SMS")
                lines.append(f"{cid} = {alias_lbl}\n")
        with open(
            paths["selected_extraction_contacts_file"], "w", encoding="utf-8"
        ) as f_sel:
            f_sel.writelines(lines)
