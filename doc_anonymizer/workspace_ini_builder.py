# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Initialisation de l'arborescence et génération de config.ini d'un dossier."""

import configparser
import os
import shutil
from typing import Dict, Tuple
from doc_anonymizer.config_paths_helper import get_shared_lexicon_path


def scaffold_workspace_tree(ws_dir: str, root_dir: str) -> Tuple[str, str]:
    """Crée les sous-répertoires, fichiers initiaux et copie les villes."""
    for sub in (
        "input_documents",
        "input_contacts",
        "contacts",
        "transcriptions",
        "results",
        "audits",
    ):
        os.makedirs(os.path.join(ws_dir, sub), exist_ok=True)
    for rel_file in (
        "contacts/contacts.txt",
        "contacts/contacts_manuels.txt",
        "contacts/mots_exclus_dossier.txt",
        "audits/residual_names_copy.txt",
    ):
        full_f: str = os.path.join(ws_dir, rel_file)
        if not os.path.exists(full_f):
            open(full_f, "w", encoding="utf-8").close()
    shared_data: str = os.path.join(root_dir, "data")
    ws_locations: str = os.path.join(ws_dir, "contacts", "villes_masquees.txt")
    local_loc: str = os.path.join(shared_data, "villes_masquees.txt")
    default_locations: str = (
        local_loc
        if os.path.isfile(local_loc)
        else get_shared_lexicon_path("locations_file")
    )
    if default_locations and os.path.isfile(default_locations):
        shutil.copy2(default_locations, ws_locations)
    elif not os.path.exists(ws_locations):
        open(ws_locations, "w", encoding="utf-8").close()
    return shared_data, ws_locations


def _build_ini_paths_section(ws_dir: str) -> Dict[str, str]:
    """Construit la section [paths] du config.ini isolé."""
    return {
        "root_dir": ws_dir,
        "sources_dir": os.path.join(ws_dir, "input_documents"),
        "input_contacts_dir": os.path.join(ws_dir, "input_contacts"),
        "contacts_dir": os.path.join(ws_dir, "contacts"),
        "transcriptions_dir": os.path.join(ws_dir, "transcriptions"),
        "results_dir": os.path.join(ws_dir, "results"),
        "contacts_file": os.path.join(ws_dir, "contacts", "contacts.txt"),
        "selected_extraction_contacts_file": os.path.join(
            ws_dir, "contacts", "selected_extraction_contacts.txt"
        ),
        "surnames_contacts_file": os.path.join(
            ws_dir, "contacts", "contact_surnames.txt"
        ),
        "mapping_file": os.path.join(ws_dir, "contacts", "mapping.json"),
        "manual_contacts_file": os.path.join(
            ws_dir, "contacts", "contacts_manuels.txt"
        ),
        "discovered_contacts_file": os.path.join(
            ws_dir, "contacts", "discovered_email_contacts.txt"
        ),
        "discovered_chats_file": os.path.join(
            ws_dir, "contacts", "discovered_chat_contacts.txt"
        ),
        "all_sms_numbers_file": os.path.join(ws_dir, "audits", "all_sms_numbers.txt"),
        "all_emails_file": os.path.join(ws_dir, "audits", "all_found_emails.txt"),
        "audit_report_file": os.path.join(ws_dir, "audits", "residual_names_audit.txt"),
        "audit_copy_file": os.path.join(ws_dir, "audits", "residual_names_copy.txt"),
        "extraction_report_file": os.path.join(
            ws_dir, "audits", "extraction_report.txt"
        ),
    }


def write_initial_workspace_ini(
    ini_path: str, ws_dir: str, shared_data: str, ws_locations: str
) -> None:
    """Écrit le fichier config.ini complet d'un nouvel espace de travail."""
    local_fn: str = os.path.join(shared_data, "prenoms.txt")
    local_col: str = os.path.join(shared_data, "collisions_noms.txt")
    cfg = configparser.ConfigParser()
    cfg["paths"] = _build_ini_paths_section(ws_dir)
    cfg["files"] = {
        "csv_directory": os.path.join(ws_dir, "input_contacts"),
        "first_names_file": (
            local_fn
            if os.path.isfile(local_fn)
            else get_shared_lexicon_path("first_names_file")
        ),
        "locations_file": ws_locations,
        "surname_collisions_file": (
            local_col
            if os.path.isfile(local_col)
            else get_shared_lexicon_path("surname_collisions_file")
        ),
        "excluded_words_file": os.path.join(
            ws_dir, "contacts", "mots_exclus_dossier.txt"
        ),
        "inverted_output_file": os.path.join(ws_dir, "contacts", "contacts.txt"),
    }
    cfg["extraction"] = {
        "enable_ocr": "true",
        "enable_audio": "true",
        "ignored_dirs": (
            "extracted_texts, anonymized_results, output_contacts, audits, "
            "pack_avocat, filtered_exports, dossier_complet_ia, "
            "retour_ia_brut, retour_ia_nominatif, "
            "data, docs, venv, .venv, .git, __pycache__, common, tools, tests"
        ),
    }
    with open(ini_path, "w", encoding="utf-8") as f_ini:
        cfg.write(f_ini)


def ensure_isolated_contacts_ini(
    abs_ini: str, ws_dir: str, cfg: configparser.ConfigParser
) -> None:
    """Garantit que csv_directory et les sorties contacts sont isolés."""
    if not os.path.isfile(abs_ini):
        return
    in_contacts: str = os.path.join(ws_dir, "input_contacts")
    contacts_dir: str = os.path.join(ws_dir, "contacts")
    inter_dir: str = os.path.join(contacts_dir, ".intermediates")
    ws_norm: str = os.path.normcase(os.path.abspath(ws_dir))
    dirty: bool = False
    if not cfg.has_section("files"):
        cfg.add_section("files")
        dirty = True
    cur_csv: str = cfg.get("files", "csv_directory", fallback="").strip()
    cur_csv_abs: str = (
        os.path.normcase(os.path.abspath(cur_csv)) if os.path.isabs(cur_csv) else ""
    )
    if not cur_csv_abs or not cur_csv_abs.startswith(ws_norm + os.sep):
        cfg.set("files", "csv_directory", in_contacts)
        dirty = True
    expected_files: Dict[str, str] = {
        "output_file": os.path.join(inter_dir, "indexed_contacts.txt"),
        "anonymized_output_file": os.path.join(inter_dir, "anonymized_contacts.txt"),
        "surnames_output_file": os.path.join(inter_dir, "contact_surnames.txt"),
        "deduplicated_output_file": os.path.join(
            inter_dir, "deduplicated_contacts.txt"
        ),
        "suggested_first_names_file": os.path.join(
            inter_dir, "suggested_first_names.txt"
        ),
        "inverted_output_file": os.path.join(contacts_dir, "contacts.txt"),
        "manual_contacts_file": os.path.join(contacts_dir, "contacts_manuels.txt"),
        "discovered_contacts_file": os.path.join(
            contacts_dir, "discovered_email_contacts.txt"
        ),
    }
    for key, target_p in expected_files.items():
        cur_v: str = cfg.get("files", key, fallback="").strip()
        cur_v_abs: str = (
            os.path.normcase(os.path.abspath(cur_v)) if os.path.isabs(cur_v) else ""
        )
        if not cur_v_abs or not cur_v_abs.startswith(ws_norm + os.sep):
            cfg.set("files", key, target_p)
            dirty = True
    if dirty:
        try:
            with open(abs_ini, "w", encoding="utf-8") as f_out:
                cfg.write(f_out)
        except OSError:
            pass


def build_workspace_paths_dict(
    ws_dir: str, cfg: configparser.ConfigParser
) -> Dict[str, str]:
    """Construit le dictionnaire complet des chemins résolus du dossier."""

    def _get(key: str, default_rel: str) -> str:
        """Lit une option INI depuis paths ou files avec repli relatif."""
        raw: str = ""
        for sec in ("paths", "files", "PATHS", "FILES"):
            if cfg.has_option(sec, key):
                raw = cfg.get(sec, key).strip()
                break
        val: str = raw or default_rel
        return val if os.path.isabs(val) else os.path.abspath(os.path.join(ws_dir, val))

    return {
        "workspace_root": ws_dir,
        "workspace_dir": ws_dir,
        "sources_dir": _get("sources_dir", "input_documents"),
        "input_contacts_dir": _get("input_contacts_dir", "input_contacts"),
        "contacts_dir": _get("contacts_dir", "contacts"),
        "transcriptions_dir": _get("transcriptions_dir", "transcriptions"),
        "results_dir": _get("results_dir", "results"),
        "contacts_file": _get(
            "contacts_file", os.path.join("contacts", "contacts.txt")
        ),
        "selected_extraction_contacts_file": _get(
            "selected_extraction_contacts_file",
            os.path.join("contacts", "selected_extraction_contacts.txt"),
        ),
        "mapping_file": _get("mapping_file", os.path.join("contacts", "mapping.json")),
        "manual_contacts_file": _get(
            "manual_contacts_file", os.path.join("contacts", "contacts_manuels.txt")
        ),
        "locations_file": _get(
            "locations_file", os.path.join("contacts", "villes_masquees.txt")
        ),
        "audit_copy_file": _get(
            "audit_copy_file", os.path.join("audits", "residual_names_copy.txt")
        ),
        "excluded_words_file": _get(
            "excluded_words_file",
            os.path.join("contacts", "mots_exclus_dossier.txt"),
        ),
        "audit_report_file": _get(
            "audit_report_file", os.path.join("audits", "residual_names_audit.txt")
        ),
    }
