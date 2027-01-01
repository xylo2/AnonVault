# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Utilitaires de normalisation et construction des fiches numéros SMS."""

import os
import re
from typing import Any, Dict, Set
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.text_utils import DocumentTextUtils


def canonical_sms_phone(raw_phone: str) -> str:
    """Normalise un numéro SMS au format canonique FR 0XXXXXXXXX ou +CCXXXX."""
    norm: str = normalize_phone_identifier(raw_phone)
    if not norm:
        return ""
    any_p: str = DocumentTextUtils.normalize_any_phone(norm)
    return any_p if any_p else norm


def is_short_sms_number(phone: str) -> bool:
    """Indique si un identifiant SMS est un numéro court (4-7 chiffres)."""
    clean: str = (phone or "").strip()
    if not clean or "@" in clean:
        return False
    if any(ch.isalpha() for ch in clean):
        return True
    digits: str = re.sub(r"\D", "", clean)
    if not digits:
        return False
    return len(digits) < 9 if clean.startswith("+") else len(digits) < 8


def is_sms_backup_xml_file(xml_path: str) -> bool:
    """Vérifie si un fichier .xml est un export SMS/MMS."""
    if (
        not xml_path
        or not os.path.isfile(xml_path)
        or not xml_path.lower().endswith(".xml")
    ):
        return False
    try:
        with open(xml_path, "r", encoding="utf-8", errors="ignore") as f_in:
            head: str = f_in.read(2048).lower()
        return any(tag in head for tag in ("<smses", "<sms ", "<mms "))
    except OSError:
        return False


def build_sms_filter_entry(
    norm_num: str,
    info: Dict[str, Any],
    existing_wl: Set[str],
    known_names: Dict[str, str],
) -> Dict[str, Any]:
    """Construit une fiche de numéro SMS normalisée et sélectionnée."""
    short_flag: bool = is_short_sms_number(norm_num)
    is_kept: bool = (
        (norm_num in existing_wl)
        if existing_wl
        else (norm_num in known_names and not short_flag)
    )
    resolved_name: str = known_names.get(norm_num) or str(info.get("name") or "")
    default_lbl: str = (
        "[Numéro court / Automate]"
        if short_flag
        else "Correspondant SMS non enregistré"
    )
    disp_name: str = (
        f"[Numéro court] {resolved_name}"
        if (short_flag and resolved_name)
        else (resolved_name or default_lbl)
    )
    return {
        "phone": norm_num,
        "display_name": disp_name,
        "count": int(info.get("count", 0)),
        "is_short": short_flag,
        "selected": is_kept,
    }
