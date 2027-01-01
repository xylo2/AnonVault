# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement des sources annexes (coffre, documents, règles) pour le catalogue."""

import configparser
import json
import os
from typing import Any, Dict, List
from text_anonymizer.deanon_vault import DeanonVaultManager


def load_vault_entries(loader: Any) -> None:
    """Charge les entrées du coffre de réversibilité deanon_vault.json."""
    ws_root: str = loader.paths.get("workspace_root", "")
    audit_rep: str = loader.paths.get("audit_report_file", "")
    candidates: List[str] = [
        os.path.join(os.path.dirname(audit_rep), "deanon_vault.json")
        if audit_rep
        else "",
        os.path.join(ws_root, "audits", "deanon_vault.json") if ws_root else "",
    ]
    for vault_p in candidates:
        if not vault_p or not os.path.isfile(vault_p):
            continue
        vault = DeanonVaultManager(vault_p)
        vault.load()
        for token, cands in vault.get_all_ranked_entries().items():
            if not cands:
                continue
            is_gen: bool = token.startswith("[") or token.startswith(
                ("EMAIL_", "TEL_", "Contact_")
            )
            for idx, (orig_val, category) in enumerate(cands):
                lbl: str = f"Coffre ({category})"
                if not is_gen:
                    loader.vote_person_candidate(
                        token, orig_val, lbl, weight=10 if idx == 0 else 4
                    )
                loader.register_token_candidate(
                    token, orig_val, lbl, prepend=(idx == 0)
                )


def load_dates_and_locations_sources(loader: Any) -> None:
    """Charge les dates sensibles et lieux masqués depuis config.ini et fichier."""
    ws_root: str = loader.paths.get("workspace_root", "")
    ini_path: str = os.path.join(ws_root, "config.ini") if ws_root else ""
    if ini_path and os.path.isfile(ini_path):
        cfg = configparser.ConfigParser()
        try:
            cfg.read(ini_path, encoding="utf-8")
            for d_item in cfg.get(
                "anonymization", "masked_birth_dates", fallback=""
            ).split(","):
                if d_item.strip():
                    loader.register_date_candidate(d_item.strip(), "Config dossier")
            for loc_item in cfg.get("anonymizer", "extra_locations", fallback="").split(
                ","
            ):
                if loc_item.strip():
                    loader.register_location_candidate(
                        loc_item.strip(), "Config dossier"
                    )
        except Exception:
            pass
    loc_file: str = loader.paths.get("locations_file", "") or (
        os.path.join(ws_root, "contacts", "villes_masquees.txt") if ws_root else ""
    )
    if loc_file and os.path.isfile(loc_file):
        try:
            with open(loc_file, "r", encoding="utf-8", errors="ignore") as f_loc:
                for raw_ln in f_loc:
                    ln: str = raw_ln.strip()
                    if ln and not ln.startswith("#"):
                        loader.register_location_candidate(ln, "Villes masquées")
        except OSError:
            pass


def _register_mapping_pair(
    loader: Any, ws_root: str, anon_str: str, target_file: str, label: str
) -> None:
    """Enregistre les variantes de chemin ou PIECE_XXX d'une pièce mappée."""
    if not target_file or not anon_str:
        return
    anon_unix: str = anon_str.replace("\\", "/")
    anon_base: str = os.path.basename(anon_unix)
    tgt_unix: str = target_file.replace("\\", "/")
    rel_tgt: str = (
        os.path.relpath(target_file, ws_root).replace("\\", "/")
        if ws_root
        else tgt_unix
    )
    chosen: str = rel_tgt if (ws_root and not rel_tgt.startswith("..")) else tgt_unix
    loader.register_doc_candidate(anon_str, chosen, label)
    loader.register_doc_candidate(anon_unix, chosen, label)
    loader.register_doc_candidate(anon_base, os.path.basename(tgt_unix), label)


def load_document_references_sources(loader: Any) -> None:
    """Charge les correspondances lots anonymisés / PIECE_XXX <-> pièces sources."""
    ws_root: str = loader.paths.get("workspace_root", "")
    audit_rep: str = loader.paths.get("audit_report_file", "")
    candidates: List[str] = [
        os.path.join(os.path.dirname(audit_rep), "source_files_mapping.json")
        if audit_rep
        else "",
        os.path.join(ws_root, "audits", "source_files_mapping.json") if ws_root else "",
    ]
    for map_p in candidates:
        if not map_p or not os.path.isfile(map_p):
            continue
        try:
            with open(map_p, "r", encoding="utf-8") as f_m:
                payload = json.load(f_m)
            files_map = (
                payload.get("files", payload) if isinstance(payload, dict) else {}
            )
            if not isinstance(files_map, dict):
                continue
            for anon_key, meta in files_map.items():
                if not isinstance(meta, dict) or not str(anon_key).strip():
                    continue
                anon_s: str = str(anon_key).strip()
                piece_id: str = str(meta.get("piece_id") or "").strip()
                ext_f: str = str(meta.get("extracted_file") or "").strip()
                orig_f: str = str(meta.get("original_source_file") or "").strip()
                for ref_key in (anon_s, piece_id):
                    _register_mapping_pair(
                        loader, ws_root, ref_key, ext_f, "Transcription extraite"
                    )
                    _register_mapping_pair(
                        loader, ws_root, ref_key, orig_f, "Fichier source original"
                    )
        except (OSError, json.JSONDecodeError):
            pass


def load_catalog_rule_files(loader: Any, coord_to_name: Dict[str, str]) -> None:
    """Charge mapping.json, contacts_manuels.txt et contacts.txt dans le catalogue."""
    mapping_file: str = loader.paths.get("mapping_file", "")
    if mapping_file and os.path.isfile(mapping_file):
        try:
            with open(mapping_file, "r", encoding="utf-8") as f_m:
                data = json.load(f_m)
            if isinstance(data, dict):
                for info in data.values():
                    if isinstance(info, dict):
                        alias: str = str(info.get("alias") or "").strip()
                        real_name: str = str(info.get("real_name") or "").strip()
                        if alias and real_name:
                            loader.vote_person_candidate(
                                alias, real_name, "Carnet contacts", weight=2
                            )
        except (OSError, json.JSONDecodeError):
            pass
    for key_name, label, w in (
        ("manual_contacts_file", "Règle manuelle", 5),
        ("contacts_file", "Catalogue contacts", 1),
    ):
        fpath: str = loader.paths.get(key_name, "")
        if fpath and os.path.isfile(fpath):
            _parse_deanon_rule_file(loader, fpath, label, w, coord_to_name)


def _parse_deanon_rule_file(
    loader: Any, fpath: str, label: str, weight: int, coord_to_name: Dict[str, str]
) -> None:
    """Analyse les lignes Cible = Alias d'un fichier de règles pour désanonymiser."""
    try:
        with open(fpath, "r", encoding="utf-8", errors="ignore") as f_c:
            for raw_ln in f_c:
                ln: str = raw_ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    continue
                left_k, right_v = [x.strip() for x in ln.split("=", 1)]
                if not left_k or not right_v:
                    continue
                if right_v == "[DATE_MASQUEE]":
                    loader.register_date_candidate(left_k, label)
                elif right_v in {
                    "[LIEU_MASQUE]",
                    "[ADRESSE_MASQUEE]",
                    "[ETABLISSEMENT_LIEU_MASQUE]",
                }:
                    loader.register_token_candidate(right_v, left_k, label)
                    loader.register_location_candidate(left_k, label)
                elif not right_v.startswith("["):
                    if loader.is_coordinate_value(left_k):
                        if right_v.startswith(("EMAIL_", "TEL_", "Contact_")):
                            loader.register_token_candidate(right_v, left_k, label)
                        resolved_real: str = coord_to_name.get(left_k.lower(), "")
                        if resolved_real:
                            loader.vote_person_candidate(
                                right_v, resolved_real, label, weight=weight
                            )
                    else:
                        loader.vote_person_candidate(
                            right_v, left_k, label, weight=weight
                        )
    except OSError:
        pass
