# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement des fichiers de règles de contacts et de mapping.json."""

import json
import os
from typing import Any, Dict, List, Set, Tuple
from doc_anonymizer.contact_catalog_parser import normalize_phone_identifier


def inject_rule_files_entries(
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
        _parse_single_rule_file(fpath, origin_lbl, grouped, known_idents, by_alias)


def _parse_single_rule_file(
    fpath: str,
    origin_lbl: str,
    grouped: Dict[str, Dict[str, Any]],
    known_idents: Set[str],
    by_alias: Dict[str, Dict[str, Any]],
) -> None:
    """Lit et fusionne les lignes Cible = Alias d'un fichier de règles."""
    try:
        with open(fpath, "r", encoding="utf-8", errors="ignore") as f_in:
            for raw_ln in f_in:
                ln: str = raw_ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                left, right = [x.lstrip("* ").strip() for x in ln.split("=", 1)]
                if not left or not right or right.startswith("["):
                    continue
                is_coord: bool = ("@" in left) or any(ch.isdigit() for ch in left)
                norm_id: str = (
                    normalize_phone_identifier(left).lower()
                    if is_coord
                    else left.lower()
                )
                if norm_id in known_idents:
                    continue
                known_idents.add(norm_id)
                _merge_or_create_rule_entry(
                    left, right, is_coord, origin_lbl, grouped, by_alias
                )
    except OSError:
        pass


def _merge_or_create_rule_entry(
    left: str,
    right: str,
    is_coord: bool,
    origin_lbl: str,
    grouped: Dict[str, Dict[str, Any]],
    by_alias: Dict[str, Dict[str, Any]],
) -> None:
    """Rattache une règle à une fiche existante ou crée une entrée découverte."""
    als_low: str = right.lower()
    if als_low in by_alias:
        target_entry = by_alias[als_low]
        if is_coord and left not in target_entry["identifiers"]:
            target_entry["identifiers"].append(left)
        elif not is_coord and target_entry["display_name"].startswith("Contact_"):
            target_entry["display_name"] = left
        return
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


def load_catalog_mapping_and_txt(
    paths: Dict[str, str],
    grouped: Dict[str, Dict[str, Any]],
    known_idents: Set[str],
) -> None:
    """Charge mapping.json ou contacts.txt dans grouped."""
    mapping_path, contacts_txt = paths["mapping_file"], paths["contacts_file"]
    if os.path.isfile(mapping_path):
        _load_mapping_json(mapping_path, grouped, known_idents)
    if not grouped and os.path.isfile(contacts_txt):
        _load_contacts_txt(contacts_txt, grouped, known_idents)


def _load_mapping_json(
    mapping_path: str,
    grouped: Dict[str, Dict[str, Any]],
    known_idents: Set[str],
) -> None:
    """Charge les fiches de mapping.json dans grouped."""
    try:
        with open(mapping_path, "r", encoding="utf-8") as f_m:
            mapping_data = json.load(f_m)
        if not isinstance(mapping_data, dict):
            return
        for raw_ident, info in mapping_data.items():
            if not isinstance(info, dict):
                continue
            alias: str = str(info.get("alias") or "").strip()
            real_name: str = str(
                info.get("real_name") or info.get("name") or alias
            ).strip()
            ident_str: str = str(raw_ident).lstrip("* ").strip()
            if not (alias or real_name):
                continue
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
                known_idents.add(normalize_phone_identifier(ident_str).lower())
    except (OSError, json.JSONDecodeError):
        pass


def _load_contacts_txt(
    contacts_txt: str,
    grouped: Dict[str, Dict[str, Any]],
    known_idents: Set[str],
) -> None:
    """Charge les lignes Cible = Alias de contacts.txt dans grouped."""
    with open(contacts_txt, "r", encoding="utf-8", errors="ignore") as f_c:
        for raw_ln in f_c:
            ln: str = raw_ln.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            left, right = [x.lstrip("* ").strip() for x in ln.split("=", 1)]
            if not (left and right):
                continue
            is_coord: bool = ("@" in left) or any(ch.isdigit() for ch in left)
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
                known_idents.add(normalize_phone_identifier(left).lower())
