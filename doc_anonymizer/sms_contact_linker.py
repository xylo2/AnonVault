# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Attribution ou création d'un contact pour un numéro SMS non enregistré."""

import json
import os
from typing import Any, Dict, List
from doc_anonymizer.contact_catalog_parser import (
    build_person_initial_alias,
    normalize_phone_identifier,
)
from contact_normalizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.text_utils import DocumentTextUtils


class SmsContactLinker:
    """Associe un numéro SMS à un contact existant ou crée un nouveau contact."""

    def __init__(self, paths: Dict[str, str]) -> None:
        """Initialise le service d'association SMS avec les chemins du dossier."""
        self.paths: Dict[str, str] = paths
        self.grouping: ContactGroupingService = ContactGroupingService(paths)

    @staticmethod
    def _canonical_phone(raw_phone: str) -> str:
        """Normalise un numéro de téléphone pour la clé d'indexation."""
        norm: str = normalize_phone_identifier(raw_phone)
        any_p: str = DocumentTextUtils.normalize_any_phone(norm or raw_phone)
        return any_p if any_p else norm

    def assign_phone_to_existing_contact(
        self,
        raw_phone: str,
        target_contact: Dict[str, Any],
        all_items: List[Dict[str, Any]],
    ) -> str:
        """Rattache le numéro SMS à un contact existant et met à jour les règles."""
        phone: str = self._canonical_phone(raw_phone)
        disp_name: str = str(target_contact.get("display_name") or "").strip()
        if not phone or not disp_name:
            return ""
        alias_val: str = str(target_contact.get("alias") or "").strip() or (
            build_person_initial_alias("", "", fallback=disp_name)
        )
        existing_ids: List[str] = [
            str(x).strip()
            for x in target_contact.get("identifiers", [])
            if str(x).strip()
        ]
        if phone not in existing_ids:
            existing_ids.append(phone)
        if disp_name not in existing_ids:
            existing_ids.append(disp_name)
        overrides = self.grouping.load_overrides()
        overrides["splits"].pop(self.grouping._norm_key(phone), None)
        overrides["merges"][disp_name.lower()] = {
            "display_name": disp_name,
            "alias": alias_val,
            "identifiers": existing_ids,
        }
        self.grouping.save_overrides(overrides)
        self.grouping._sync_contacts_txt_rules(all_items, overrides)
        self._persist_phone_rule(phone, alias_val)
        self._mark_contact_kept(disp_name)
        return disp_name

    def create_contact_for_phone(self, raw_phone: str, new_contact_name: str) -> str:
        """Crée un nouveau contact manuel pour le numéro SMS et l'enregistre."""
        phone: str = self._canonical_phone(raw_phone)
        clean_name: str = new_contact_name.strip()
        if not phone or not clean_name:
            return ""
        alias_val: str = build_person_initial_alias("", "", fallback=clean_name)
        self._persist_phone_rule(phone, alias_val, person_name=clean_name)
        self._mark_contact_kept(clean_name)
        return clean_name

    def _persist_phone_rule(
        self, phone: str, alias_val: str, person_name: str = ""
    ) -> None:
        """
        Inscrit la règle téléphone = alias (et nom = alias) dans contacts_manuels.txt.
        """
        manual_file: str = self.paths.get("manual_contacts_file", "")
        if not manual_file:
            return
        os.makedirs(os.path.dirname(manual_file), exist_ok=True)
        rules: Dict[str, str] = {}
        if os.path.isfile(manual_file):
            with open(manual_file, "r", encoding="utf-8", errors="ignore") as f_in:
                for raw_ln in f_in:
                    ln: str = raw_ln.strip()
                    if ln and not ln.startswith("#") and "=" in ln:
                        lk, rv = [x.strip() for x in ln.split("=", 1)]
                        if lk and rv:
                            rules[lk] = rv
        rules[phone] = alias_val
        if person_name:
            rules[person_name] = alias_val
        DocumentTextUtils.atomic_write_text(
            manual_file,
            "".join(
                f"{k} = {v}\n"
                for k, v in sorted(rules.items(), key=lambda x: x[0].lower())
            ),
        )

    def _mark_contact_kept(self, display_name: str) -> None:
        """Enregistre la décision 'keep' dans contacts_decisions.json."""
        c_dir: str = self.paths.get("contacts_dir", "")
        if not c_dir:
            return
        os.makedirs(c_dir, exist_ok=True)
        dec_path: str = os.path.join(c_dir, "contacts_decisions.json")
        decisions: Dict[str, str] = {}
        if os.path.isfile(dec_path):
            try:
                with open(dec_path, "r", encoding="utf-8") as f_d:
                    loaded = json.load(f_d)
                if isinstance(loaded, dict):
                    decisions = {str(k).lower(): str(v) for k, v in loaded.items()}
            except (OSError, json.JSONDecodeError):
                pass
        decisions[display_name.lower()] = "keep"
        DocumentTextUtils.atomic_write_text(
            dec_path, json.dumps(decisions, ensure_ascii=False, indent=2)
        )
