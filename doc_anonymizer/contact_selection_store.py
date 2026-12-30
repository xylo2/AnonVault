# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Source de vérité unique pour la persistance des sélections de contacts."""

import json
import os
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.contact_catalog_parser import normalize_phone_identifier
from doc_anonymizer.text_utils import DocumentTextUtils


class ContactSelectionStore:
    """Centralise contacts_decisions.json et ses fichiers dérivés."""

    VALID_DECISIONS: Set[str] = {"undecided", "keep", "ignore"}

    @staticmethod
    def decisions_path(contacts_dir: str) -> str:
        """Retourne le chemin canonique de contacts_decisions.json."""
        return os.path.join(os.path.realpath(contacts_dir), "contacts_decisions.json")

    @staticmethod
    def whitelist_path(contacts_dir: str) -> str:
        """Retourne le chemin canonique de whitelist_contacts.json."""
        return os.path.join(os.path.realpath(contacts_dir), "whitelist_contacts.json")

    @classmethod
    def load_decisions_map(cls, contacts_dir: str) -> Dict[str, str]:
        """Charge le dictionnaire {nom_normalise: statut} depuis le disque."""
        dec_p: str = cls.decisions_path(contacts_dir)
        if not os.path.isfile(dec_p):
            return {}
        try:
            with open(dec_p, "r", encoding="utf-8") as f_in:
                raw = json.load(f_in)
            if not isinstance(raw, dict):
                return {}
            result: Dict[str, str] = {}
            for key, val in raw.items():
                clean_k: str = str(key or "").strip().lower()
                clean_v: str = str(val or "").strip()
                if clean_k and clean_v in cls.VALID_DECISIONS:
                    result[clean_k] = clean_v
            return result
        except (OSError, json.JSONDecodeError):
            return {}

    @classmethod
    def has_active_selection(
        cls, contacts_dir: str, selected_txt_path: str = ""
    ) -> bool:
        """Indique si une sélection explicite de contacts existe dans le dossier."""
        if os.path.isfile(cls.decisions_path(contacts_dir)):
            return True
        return bool(selected_txt_path and os.path.isfile(selected_txt_path))

    @classmethod
    def save_selection(cls, paths: Dict[str, str], items: List[Dict[str, Any]]) -> int:
        """Persiste contacts_decisions.json et synchronise les fichiers dérivés."""
        c_dir: str = os.path.realpath(paths["contacts_dir"])
        os.makedirs(c_dir, exist_ok=True)
        decisions_out: Dict[str, str] = {}
        kept_entries: List[str] = []
        seen_entries: Set[str] = set()
        kept_contacts: int = 0
        for item in items:
            d_name: str = str(item.get("display_name") or "").strip()
            raw_dec = item.get("decision") or (
                "keep" if item.get("selected") else "ignore"
            )
            dec: str = (
                str(raw_dec)
                if str(raw_dec) in cls.VALID_DECISIONS
                else ("keep" if item.get("selected") else "ignore")
            )
            item["decision"], item["selected"] = dec, (dec != "ignore")
            if d_name:
                decisions_out[d_name.lower()] = dec
            if dec != "ignore":
                kept_contacts += 1
                cls._append_item_whitelist_entries(
                    item, d_name, dec, kept_entries, seen_entries
                )
        DocumentTextUtils.atomic_write_text(
            cls.decisions_path(c_dir),
            json.dumps(decisions_out, ensure_ascii=False, indent=2),
        )
        DocumentTextUtils.atomic_write_text(
            cls.whitelist_path(c_dir),
            json.dumps(kept_entries, ensure_ascii=False, indent=2),
        )
        cls.sync_selected_extraction_file(paths, kept_entries)
        return kept_contacts

    @staticmethod
    def _append_item_whitelist_entries(
        item: Dict[str, Any],
        display_name: str,
        decision: str,
        kept_entries: List[str],
        seen_entries: Set[str],
    ) -> None:
        """Ajoute les coordonnées et le nom d'un contact retenu sans doublon."""
        is_sms_disc: bool = str(item.get("source_origin") or "") == "SMS découvert"
        if not (is_sms_disc and decision == "undecided"):
            for ident in item.get("identifiers", []):
                val: str = str(ident).lstrip("* ").strip()
                if val and val not in seen_entries:
                    seen_entries.add(val)
                    kept_entries.append(val)
        if display_name and display_name not in seen_entries:
            seen_entries.add(display_name)
            kept_entries.append(display_name)

    @staticmethod
    def sync_selected_extraction_file(
        paths: Dict[str, str], kept_identifiers: List[str]
    ) -> None:
        """Synchronise selected_extraction_contacts.txt depuis la liste retenue."""
        alias_lookup: Dict[str, str] = {}
        mapping_p: str = paths.get("mapping_file", "")
        if mapping_p and os.path.isfile(mapping_p):
            try:
                with open(mapping_p, "r", encoding="utf-8") as f_m:
                    m_data = json.load(f_m)
                if isinstance(m_data, dict):
                    for k, v in m_data.items():
                        if isinstance(v, dict) and v.get("alias"):
                            norm_k: str = normalize_phone_identifier(str(k)).lower()
                            alias_lookup[norm_k] = str(v["alias"]).strip()
            except (OSError, json.JSONDecodeError):
                pass
        lines: List[str] = []
        for ident in kept_identifiers:
            cid: str = normalize_phone_identifier(ident.strip())
            if cid and ("@" in cid or any(ch.isdigit() for ch in cid)):
                alias_lbl: str = alias_lookup.get(cid.lower(), "Contact_SMS")
                lines.append(f"{cid} = {alias_lbl}\n")
        sel_p: str = paths.get("selected_extraction_contacts_file", "")
        if sel_p:
            DocumentTextUtils.atomic_write_text(sel_p, "".join(lines))

    @classmethod
    def resolve_allowed_sets(
        cls, contacts_dir: str, normalize_phone_fn: Any
    ) -> Tuple[Optional[Set[str]], Optional[Set[str]], Optional[Set[str]]]:
        """Résout (phones, emails, names) depuis whitelist_contacts.json."""
        wl_p: str = cls.whitelist_path(contacts_dir)
        if not os.path.isfile(wl_p):
            return None, None, None
        phones: Set[str] = set()
        emails: Set[str] = set()
        names: Set[str] = set()
        try:
            with open(wl_p, "r", encoding="utf-8") as f_in:
                raw = json.load(f_in)
            if isinstance(raw, list):
                for entry in raw:
                    val: str = str(entry or "").strip()
                    if not val:
                        continue
                    if "@" in val:
                        emails.add(DocumentTextUtils.normalize_identifier(val))
                    elif ph := normalize_phone_fn(val):
                        phones.add(ph)
                    elif len(nw := DocumentTextUtils.normalize_word(val)) >= 2:
                        names.add(nw)
        except (OSError, json.JSONDecodeError):
            pass
        return phones, emails, names
