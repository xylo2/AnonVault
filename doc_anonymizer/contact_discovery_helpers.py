# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Aides d'extraction et fusion des correspondants e-mail pour l'étape 2."""

from typing import Any, Dict, List, Optional, Set
from common.core_utils import SharedCoreUtils
from doc_anonymizer.contact_catalog_parser import build_person_initial_alias
from document_extractor.exchange_address_decoder import resolve_exchange_contact


def find_matching_contact_entry(
    grouped: Dict[str, Dict[str, Any]], display_name: str, alias: str
) -> Optional[Dict[str, Any]]:
    """Recherche un contact existant partageant le même nom ou alias."""
    norm_disp: str = SharedCoreUtils.normalize_compact_text(display_name)
    norm_alias: str = SharedCoreUtils.normalize_compact_text(alias)
    for entry in grouped.values():
        e_disp: str = SharedCoreUtils.normalize_compact_text(
            str(entry.get("display_name") or "")
        )
        e_alias: str = SharedCoreUtils.normalize_compact_text(
            str(entry.get("alias") or "")
        )
        if norm_disp and norm_disp in {e_disp, e_alias}:
            return entry
        if (
            norm_alias
            and not norm_alias.startswith("contactmail")
            and norm_alias == e_alias
        ):
            return entry
    return None


def inject_email_archive_meta(
    meta: Dict[str, Any],
    grouped: Dict[str, Dict[str, Any]],
    known_idents: Set[str],
) -> None:
    """Injecte ou fusionne les correspondants extraits d'une archive mail."""
    contacts_map = meta.get("contacts")
    raw_counts = meta.get("contact_counts")
    counts_map = raw_counts if isinstance(raw_counts, dict) else {}
    if not isinstance(contacts_map, dict):
        return
    idx_mail: int = 1
    for raw_mail, raw_disp in sorted(contacts_map.items()):
        norm_m, disp_clean, is_ex = resolve_exchange_contact(
            str(raw_mail or ""), str(raw_disp or "")
        )
        if "@" not in norm_m or norm_m in known_idents:
            continue
        known_idents.add(norm_m)
        has_digits: bool = any(ch.isdigit() for ch in disp_clean)
        if disp_clean and not has_digits and (is_ex or len(disp_clean.split()) >= 2):
            alias_m: str = build_person_initial_alias("", "", fallback=disp_clean)
            display_m: str = disp_clean
        else:
            alias_m = f"Contact_Mail_{idx_mail:03d}"
            display_m = disp_clean or alias_m
            idx_mail += 1
        msg_cnt: int = int(counts_map.get(norm_m, 0) or 0)
        existing = find_matching_contact_entry(grouped, display_m, alias_m)
        if existing is not None:
            idents: List[str] = existing.setdefault("identifiers", [])
            if norm_m not in idents:
                idents.append(norm_m)
            existing["count"] = int(existing.get("count", 0) or 0) + msg_cnt
            continue
        grouped[f"disc|Email découvert|{display_m}|{norm_m}"] = {
            "display_name": display_m,
            "alias": alias_m,
            "identifiers": [norm_m],
            "source_origin": "Email découvert",
            "is_discovered": True,
            "count": msg_cnt,
        }
