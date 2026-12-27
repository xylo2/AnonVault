# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Importation, synchronisation et filtrage des carnets (.csv / .vcf)."""

import json
import os
import shutil
from typing import Any, Dict, List, Set, Tuple
from doc_anonymizer.contact_catalog_parser import (
    CONTACT_HEADER_HINTS,
    build_person_initial_alias,
    normalize_phone_identifier,
    parse_catalog_file_to_mapping,
)
from doc_anonymizer.contact_discovery_loader import ContactLiveDiscoveryLoader
from doc_anonymizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager

__all__ = [
    "ContactCatalogImporter",
    "build_person_initial_alias",
    "normalize_phone_identifier",
]


class ContactCatalogImporter:
    """Gère l'importation des carnets (.csv / .vcf) et des contacts découverts."""

    CONTACT_HEADER_HINTS: Set[str] = CONTACT_HEADER_HINTS

    def __init__(self, paths: Dict[str, str], ini_path: str) -> None:
        """Initialise l'importateur avec les chemins du dossier et config.ini."""
        self.paths: Dict[str, str] = paths
        self.ini_path: str = ini_path

    @classmethod
    def is_contact_catalog_file(cls, file_path: str) -> bool:
        """Détecte si un fichier .vcf ou .csv est un carnet de contacts exploitable."""
        low: str = file_path.lower()
        if not os.path.isfile(file_path):
            return False
        if low.endswith(".vcf"):
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f_v:
                    return "BEGIN:VCARD" in f_v.read(2048).upper()
            except OSError:
                return False
        if not low.endswith(".csv"):
            return False
        try:
            with open(file_path, "r", encoding="utf-8-sig", errors="ignore") as f_c:
                first_ln: str = next(iter(f_c.read(4096).splitlines()), "")
            delim: str = ";" if first_ln.count(";") > first_ln.count(",") else ","
            headers = {h.strip().lower() for h in first_ln.split(delim) if h.strip()}
            return bool(headers & cls.CONTACT_HEADER_HINTS)
        except OSError:
            return False

    @staticmethod
    def _unique_dest_path(dest_dir: str, filename: str) -> str:
        """Retourne un chemin de destination sans collision."""
        candidate: str = os.path.join(dest_dir, filename)
        if not os.path.exists(candidate):
            return candidate
        stem, ext = os.path.splitext(filename)
        idx: int = 2
        while os.path.exists(os.path.join(dest_dir, f"{stem}_{idx}{ext}")):
            idx += 1
        return os.path.join(dest_dir, f"{stem}_{idx}{ext}")

    def parse_file_to_mapping(
        self, source_file: str, mapping_data: Dict[str, Any]
    ) -> None:
        """Extrait les identités et coordonnées d'un CSV ou vCard dans mapping_data."""
        parse_catalog_file_to_mapping(source_file, self.ini_path, mapping_data)

    def _compute_contact_activity_counts(self) -> Dict[str, int]:
        """Agrège les volumes d'échanges SMS et Chats depuis les caches du dossier."""
        ws_root: str = self.paths.get("workspace_root") or os.path.dirname(
            self.paths["contacts_dir"]
        )
        audits_dir: str = os.path.join(ws_root, "audits")
        counts: Dict[str, int] = {}
        for cache_fn, root_key, sub_key in (
            (".sms_numbers_cache.json", "stats", None),
            (".chats_filter_cache.json", "metas", "participants"),
        ):
            cp: str = os.path.join(audits_dir, cache_fn)
            if not os.path.isfile(cp):
                continue
            try:
                with open(cp, "r", encoding="utf-8") as f_c:
                    raw = json.load(f_c).get(root_key)
                if isinstance(raw, dict):
                    for num, info in raw.items():
                        if isinstance(info, dict):
                            k: str = normalize_phone_identifier(str(num)).lower()
                            counts[k] = counts.get(k, 0) + int(info.get("count", 0))
                elif isinstance(raw, list):
                    for m in raw:
                        if isinstance(m, dict):
                            cnt: int = int(m.get("count", 0))
                            for p in m.get(sub_key or "", []):
                                if pk := str(p).strip().lower():
                                    counts[pk] = counts.get(pk, 0) + cnt
            except (OSError, json.JSONDecodeError):
                pass
        return counts

    def list_contact_files(self) -> List[str]:
        """Retourne les fichiers carnets (.csv / .vcf) actifs (internes et liés)."""
        found: List[str] = []
        seen: Set[str] = set()
        for dir_key in ("input_contacts_dir", "sources_dir"):
            base_d: str = self.paths.get(dir_key, "")
            if not base_d or not os.path.isdir(base_d):
                continue
            for root_p, dirs, files in os.walk(base_d):
                dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
                for fn in sorted(files):
                    if fn.startswith(".") or not fn.lower().endswith((".csv", ".vcf")):
                        continue
                    fp: str = os.path.normpath(os.path.join(root_p, fn))
                    nk: str = os.path.normcase(fp)
                    if nk not in seen and self.is_contact_catalog_file(fp):
                        seen.add(nk)
                        found.append(fp)
        ws_root: str = self.paths.get("workspace_root") or os.path.dirname(
            self.paths["contacts_dir"]
        )
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
        for fp in linked_files:
            nk = os.path.normcase(fp)
            if (
                nk not in seen
                and fp.lower().endswith((".csv", ".vcf"))
                and self.is_contact_catalog_file(fp)
            ):
                seen.add(nk)
                found.append(fp)
        return sorted(found)

    def _load_decisions_map(self) -> Dict[str, str]:
        """
        Charge contacts_decisions.json ({cle_normalisee: 'undecided'|'keep'|'ignore'}).
        """
        dec_path: str = os.path.join(
            self.paths["contacts_dir"], "contacts_decisions.json"
        )
        if not os.path.isfile(dec_path):
            return {}
        try:
            with open(dec_path, "r", encoding="utf-8") as f_d:
                raw = json.load(f_d)
            if isinstance(raw, dict):
                return {
                    str(k).lower(): str(v)
                    for k, v in raw.items()
                    if str(v) in {"undecided", "keep", "ignore"}
                }
        except (OSError, json.JSONDecodeError):
            pass
        return {}

    def _collect_recorded_sources(self, old_mapping: Dict[str, Any]) -> Set[str]:
        """
        Extrait l'ensemble normalisé des fichiers sources enregistrés dans mapping.
        """
        recorded: Set[str] = set()
        for info in old_mapping.values():
            if not isinstance(info, dict):
                continue
            for src_val in info.get("sources", []):
                clean_src: str = str(src_val).strip()
                if clean_src:
                    recorded.add(
                        os.path.normcase(os.path.normpath(os.path.abspath(clean_src)))
                    )
        return recorded

    def sync_active_catalog_sources(self) -> bool:
        """Reconstruit mapping.json et purge les contacts issus de carnets retirés."""
        mapping_path = self.paths["mapping_file"]
        contacts_txt = self.paths["contacts_file"]
        active_files: List[str] = self.list_contact_files()
        active_set: Set[str] = {
            os.path.normcase(os.path.normpath(os.path.abspath(p))) for p in active_files
        }
        old_mapping: Dict[str, Any] = {}
        if os.path.isfile(mapping_path):
            try:
                with open(mapping_path, "r", encoding="utf-8") as f_m:
                    loaded = json.load(f_m)
                if isinstance(loaded, dict):
                    old_mapping = loaded
            except (OSError, json.JSONDecodeError):
                pass
        has_sources: bool = any(
            isinstance(v, dict) and "sources" in v for v in old_mapping.values()
        )
        if (not old_mapping and not active_files) or (
            old_mapping and not has_sources and not active_files
        ):
            return False
        if has_sources and self._collect_recorded_sources(old_mapping) == active_set:
            return False
        prev_decisions: Dict[str, str] = self._load_decisions_map()
        rebuilt: Dict[str, Any] = {}
        for cf in active_files:
            self.parse_file_to_mapping(cf, rebuilt)
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        with open(mapping_path, "w", encoding="utf-8") as f_out:
            json.dump(rebuilt, f_out, ensure_ascii=False, indent=2)
        removed_keys: Set[str] = {k for k in old_mapping if k not in rebuilt}
        kept_contacts: Dict[str, str] = {}
        if os.path.isfile(contacts_txt):
            try:
                with open(
                    contacts_txt, "r", encoding="utf-8", errors="ignore"
                ) as f_old:
                    for raw_ln in f_old:
                        ln: str = raw_ln.strip()
                        if ln and not ln.startswith("#") and "=" in ln:
                            lk, rv = [x.strip() for x in ln.split("=", 1)]
                            if lk and rv and lk not in removed_keys:
                                kept_contacts[lk] = rv
            except OSError:
                pass
        for ident, info in rebuilt.items():
            if isinstance(info, dict) and info.get("alias"):
                kept_contacts[ident] = str(info["alias"]).strip()
        with open(contacts_txt, "w", encoding="utf-8") as f_ct:
            for ident, alias_val in sorted(
                kept_contacts.items(), key=lambda x: next(iter(x)).lower()
            ):
                f_ct.write(f"{ident} = {alias_val}\n")
        items = self._build_items_from_disk(prev_decisions)
        for it in items:
            dec: str = prev_decisions.get(str(it["display_name"]).lower(), "undecided")
            it["decision"], it["selected"] = dec, (dec != "ignore")
        self.save_filter_selection(items)
        return True

    def import_contact_file(self, source_file: str, move_source: bool = False) -> str:
        """Importe un carnet CSV/vCard dans input_contacts et resynchronise."""
        os.makedirs(self.paths["input_contacts_dir"], exist_ok=True)
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        dest_dir: str = self.paths["input_contacts_dir"]
        dest_path: str = (
            source_file
            if os.path.abspath(os.path.dirname(source_file))
            == os.path.abspath(dest_dir)
            else self._unique_dest_path(dest_dir, os.path.basename(source_file))
        )
        if dest_path != source_file:
            (shutil.move if move_source else shutil.copy2)(source_file, dest_path)
        self.sync_active_catalog_sources()
        return dest_path

    def _inject_discovered_sources(
        self, grouped: Dict[str, Dict[str, Any]], known_idents: Set[str]
    ) -> None:
        """Injecte les contacts découverts (e-mails, chats, SMS, audit)."""
        c_dir: str = self.paths["contacts_dir"]
        sources_spec: List[Tuple[str, str]] = [
            (
                self.paths.get("discovered_contacts_file")
                or os.path.join(c_dir, "discovered_email_contacts.txt"),
                "E-mail découvert",
            ),
            (
                self.paths.get("discovered_chats_file")
                or os.path.join(c_dir, "discovered_chat_contacts.txt"),
                "Chat découvert",
            ),
            (
                self.paths.get("manual_contacts_file")
                or os.path.join(c_dir, "contacts_manuels.txt"),
                "Audit",
            ),
        ]
        ContactLiveDiscoveryLoader.inject_rule_files(
            sources_spec, grouped, known_idents
        )
        ContactLiveDiscoveryLoader.inject_from_sms_and_chats(
            self.paths, grouped, known_idents
        )

    def _build_items_from_disk(self, decisions: Dict[str, str]) -> List[Dict[str, Any]]:
        """Construit les éléments contacts tri-state à partir du disque."""
        grouped: Dict[str, Dict[str, Any]] = {}
        known_idents: Set[str] = set()
        ContactLiveDiscoveryLoader.load_catalog_and_txt(
            self.paths, grouped, known_idents
        )
        self._inject_discovered_sources(grouped, known_idents)
        activity = self._compute_contact_activity_counts()
        raw_items: List[Dict[str, Any]] = []
        for entry in sorted(
            grouped.values(), key=lambda x: str(x["display_name"]).lower()
        ):
            idents = list(entry["identifiers"])
            disp_low = str(entry["display_name"]).lower()
            base_cnt: int = int(entry.get("count", 0) or 0)
            msg_cnt: int = (
                base_cnt
                + activity.get(disp_low, 0)
                + sum(
                    activity.get(normalize_phone_identifier(id_v).lower(), 0)
                    for id_v in idents
                )
            )
            raw_items.append({**entry, "count": msg_cnt})
        merged_items = ContactGroupingService(self.paths).apply_overrides_to_items(
            raw_items
        )
        ContactLiveDiscoveryLoader.apply_decisions_to_items(
            self.paths, merged_items, decisions
        )
        return merged_items

    def load_filter_items(self) -> List[Dict[str, Any]]:
        """Charge les contacts tri-state après purge des carnets supprimés."""
        self.sync_active_catalog_sources()
        return self._build_items_from_disk(self._load_decisions_map())

    def sync_selected_extraction_file(self, kept_identifiers: List[str]) -> None:
        """Synchronise selected_extraction_contacts.txt avec les contacts conservés."""
        ContactLiveDiscoveryLoader.sync_selected_extraction_file(
            self.paths, kept_identifiers
        )

    def save_filter_selection(self, items: List[Dict[str, Any]]) -> int:
        """Enregistre contacts_decisions.json et whitelist_contacts.json."""
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        wl_path = os.path.join(self.paths["contacts_dir"], "whitelist_contacts.json")
        dec_path = os.path.join(self.paths["contacts_dir"], "contacts_decisions.json")
        kept_entries: List[str] = []
        decisions_out: Dict[str, str] = {}
        kept_contacts: int = 0
        for item in items:
            d_name: str = str(item.get("display_name") or "").strip()
            raw_dec = item.get("decision") or (
                "keep" if item.get("selected") else "ignore"
            )
            dec: str = str(raw_dec)
            if dec not in {"undecided", "keep", "ignore"}:
                dec = "keep" if item.get("selected") else "ignore"
            item["decision"], item["selected"] = dec, (dec != "ignore")
            if d_name:
                decisions_out[d_name.lower()] = dec
            is_sms_disc: bool = str(item.get("source_origin") or "") == "SMS découvert"
            if dec != "ignore":
                kept_contacts += 1
                if not (is_sms_disc and dec == "undecided"):
                    for ident in item.get("identifiers", []):
                        val: str = str(ident).lstrip("* ").strip()
                        if val and val not in kept_entries:
                            kept_entries.append(val)
                if d_name and d_name not in kept_entries:
                    kept_entries.append(d_name)
        with open(dec_path, "w", encoding="utf-8") as f_d:
            json.dump(decisions_out, f_d, ensure_ascii=False, indent=2)
        with open(wl_path, "w", encoding="utf-8") as f_w:
            json.dump(kept_entries, f_w, ensure_ascii=False, indent=2)
        self.sync_selected_extraction_file(kept_entries)
        return kept_contacts
