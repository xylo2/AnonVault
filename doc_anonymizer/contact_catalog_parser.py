# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Parsing CSV/vCard et normalisation d'identités pour les carnets de contacts."""

import csv
import os
import re
from typing import Any, Dict, List, Set
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

_NAME_PARTICLES: Set[str] = {
    "de",
    "du",
    "des",
    "d",
    "le",
    "la",
    "les",
    "van",
    "von",
    "ben",
    "el",
    "al",
    "dos",
    "da",
    "di",
}

CONTACT_HEADER_HINTS: Set[str] = {
    "first name",
    "given name",
    "prénom",
    "prenom",
    "last name",
    "family name",
    "nom de famille",
    "nom",
    "name",
    "full name",
    "display name",
    "nom complet",
    "e-mail 1 - value",
    "email",
    "mail",
    "phone 1 - value",
    "téléphone",
    "telephone",
}


def import_vcard_classes() -> tuple[Any, Any]:
    """Importe ContactsConfig et VCardContactsReader depuis contact_normalizer."""
    ensure_sibling_path("ContactsNormalizer")
    from contact_normalizer.config_manager import ContactsConfig
    from contact_normalizer.vcard_reader import VCardContactsReader

    return ContactsConfig, VCardContactsReader


def normalize_phone_identifier(raw_phone: str) -> str:
    """Normalise un numéro de téléphone (espaces, tirets et +33 -> 0)."""
    cleaned: str = re.sub(r"[\s\u00a0\u202f.\-()]+", "", raw_phone.lstrip("* ").strip())
    if cleaned.startswith("00") and len(cleaned) > 4:
        cleaned = "+" + cleaned[2:]
    if cleaned.startswith("+33") and len(cleaned) == 12 and cleaned[1:].isdigit():
        cleaned = "0" + cleaned[3:]
    return cleaned


def _format_surname_initials(last_name: str) -> str:
    """Formate les initiales d'un nom de famille en gérant particules et apostrophes."""
    clean_ln: str = re.sub(r"[\s\u00a0\u202f]+", " ", last_name).strip()
    if not clean_ln:
        return ""
    initials: List[str] = []
    for part in [p for p in re.split(r"[\s\-]+", clean_ln) if p]:
        m_apos = re.match(
            r"^([A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ])(['\u2019])([A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ])", part
        )
        initials.append(
            f"{m_apos.group(1).upper()}{m_apos.group(2)}{m_apos.group(3).upper()}."
            if m_apos
            else f"{part[:1].upper()}."
        )
    return " ".join(initials)


def build_person_initial_alias(
    first_name: str, last_name: str, fallback: str = ""
) -> str:
    """Construit un alias anonymisé 'Prénom N.' avec gestion des particules."""
    fn: str = re.sub(r"[\s\u00a0\u202f]+", " ", first_name).strip()
    ln: str = re.sub(r"[\s\u00a0\u202f]+", " ", last_name).strip()
    if fn and ln:
        return f"{fn} {_format_surname_initials(ln)}"
    tokens: List[str] = [
        t for t in re.split(r"[\s\u00a0\u202f]+", fallback.strip()) if t
    ]
    if len(tokens) >= 2:
        split_idx: int = len(tokens) - 1
        while (
            split_idx > 1
            and tokens[split_idx - 1].lower().rstrip("'\u2019") in _NAME_PARTICLES
        ):
            split_idx -= 1
        return f"{' '.join(tokens[:split_idx])} {_format_surname_initials(' '.join(tokens[split_idx:]))}"
    return fallback.strip()


def is_phone_or_email_col(col_name: str) -> bool:
    """Vérifie si une colonne CSV contient un téléphone ou un e-mail."""
    low: str = (col_name or "").strip().lower()
    if not low or any(
        ex in low
        for ex in (
            "type",
            "label",
            "étiquette",
            "etiquette",
            "note",
            "address",
            "adresse",
        )
    ):
        return False
    return any(
        tag in low
        for tag in ("phone", "tél", "telephone", "mail", "e-mail", "courriel")
    )


def record_mapping_entry(
    mapping_data: Dict[str, Any], key: str, alias: str, real_name: str, source_tag: str
) -> None:
    """Enregistre une clé dans mapping_data en conservant la liste de ses fichiers sources."""
    existing = mapping_data.get(key)
    sources: List[str] = (
        list(existing.get("sources", [])) if isinstance(existing, dict) else []
    )
    if source_tag and source_tag not in sources:
        sources.append(source_tag)
    mapping_data[key] = {"alias": alias, "real_name": real_name, "sources": sources}


def parse_catalog_file_to_mapping(
    source_file: str, ini_path: str, mapping_data: Dict[str, Any]
) -> None:
    """Extrait les identités et coordonnées d'un fichier CSV ou vCard dans mapping_data."""
    src_tag: str = os.path.normpath(os.path.abspath(source_file))
    if source_file.lower().endswith(".csv"):
        with open(source_file, "r", encoding="utf-8-sig", newline="") as f_csv:
            first_ln: str = next(iter(f_csv.read(4096).splitlines()), "")
            f_csv.seek(0)
            delim: str = ";" if first_ln.count(";") > first_ln.count(",") else ","
            for row in csv.DictReader(f_csv, delimiter=delim):
                fn: str = (
                    row.get("First Name")
                    or row.get("Given Name")
                    or row.get("Prénom")
                    or ""
                ).strip()
                ln: str = (
                    row.get("Last Name")
                    or row.get("Family Name")
                    or row.get("Nom de famille")
                    or row.get("Nom")
                    or ""
                ).strip()
                full_name: str = (
                    f"{fn} {ln}".strip()
                    or (
                        row.get("Name")
                        or row.get("Full Name")
                        or row.get("Display Name")
                        or row.get("Nom complet")
                        or ""
                    ).strip()
                )
                if not full_name:
                    continue
                alias: str = build_person_initial_alias(fn, ln, fallback=full_name)
                record_mapping_entry(mapping_data, full_name, alias, full_name, src_tag)
                for col, val in row.items():
                    raw_v: str = (val or "").strip()
                    if raw_v and is_phone_or_email_col(col):
                        for sub in raw_v.split(":::"):
                            clean_sub: str = sub.lstrip("* ").strip()
                            if clean_sub:
                                norm_v: str = (
                                    normalize_phone_identifier(clean_sub)
                                    if "@" not in clean_sub
                                    else clean_sub.lower()
                                )
                                if norm_v:
                                    record_mapping_entry(
                                        mapping_data, norm_v, alias, full_name, src_tag
                                    )
    elif source_file.lower().endswith(".vcf"):
        ContactsConfig, VCardContactsReader = import_vcard_classes()
        for ident, full_name in VCardContactsReader(
            ContactsConfig(ini_path)
        ).parse_file(source_file):
            alias = build_person_initial_alias("", "", fallback=full_name)
            record_mapping_entry(mapping_data, full_name, alias, full_name, src_tag)
            clean_id: str = ident.lstrip("* ").strip()
            norm_v = (
                normalize_phone_identifier(clean_id)
                if "@" not in clean_id
                else clean_id.lower()
            )
            if norm_v:
                record_mapping_entry(mapping_data, norm_v, alias, full_name, src_tag)
