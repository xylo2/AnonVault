# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Point d'entrée CLI pour l'extraction et la fusion des contacts."""
import argparse
import configparser
import importlib
import os
import sys
from typing import Any, List, Optional, Tuple

ROOT_DIR: str = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.chat_prescanner import ChatContactPrescanner
from doc_anonymizer.contact_merger import ContactCatalogMerger
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path


def _load_contacts_backend() -> Tuple[Any, Any]:
    """Importe contact_normalizer via sibling_bootstrap avec repli."""
    ensure_sibling_path("ContactsNormalizer")
    candidates: List[str] = ["contact_normalizer", "google_contacts_parser"]
    for pkg_name in candidates:
        try:
            cfg_mod = importlib.import_module(f"{pkg_name}.config_manager")
            run_mod = importlib.import_module(f"{pkg_name}.pipeline_runner")
            cfg_cls = next(
                getattr(cfg_mod, attr)
                for attr in dir(cfg_mod)
                if attr.endswith("Config") and not attr.startswith("_")
            )
            run_cls = next(
                getattr(run_mod, attr)
                for attr in dir(run_mod)
                if attr.endswith("PipelineRunner") and not attr.startswith("_")
            )
            return cfg_cls, run_cls
        except (ModuleNotFoundError, StopIteration):
            continue
    raise ModuleNotFoundError("Paquet contact_normalizer introuvable.")


def _resolve_sources_dir(ini_path: str) -> str:
    """Résout le dossier sources_dir depuis config.ini."""
    abs_ini: str = os.path.abspath(ini_path)
    base_dir: str = os.path.dirname(abs_ini)
    parser = configparser.ConfigParser()
    if os.path.isfile(abs_ini):
        parser.read(abs_ini, encoding="utf-8")
    rel_src: str = parser.get(
        "paths", "sources_dir", fallback="input_documents"
    ).strip()
    return os.path.abspath(os.path.join(base_dir, rel_src))
def _ensure_fallback_dictionaries(config: Any) -> None:
    """Renseigne les dictionnaires par défaut du dépôt si absents."""
    fallbacks = {
        "first_names_file": os.path.join(ROOT_DIR, "data", "prenoms.txt"),
        "locations_file": os.path.join(ROOT_DIR, "data", "villes_masquees.txt"),
        "surname_collisions_file": os.path.join(
            ROOT_DIR, "data", "collisions_noms.txt"
        ),
        "excluded_words_file": os.path.join(ROOT_DIR, "data", "mots_exclus.txt"),
    }
    for attr, default_path in fallbacks.items():
        cur_val: str = str(getattr(config, attr, "") or "").strip()
        if (not cur_val or not os.path.isfile(cur_val)) and os.path.isfile(
            default_path
        ):
            setattr(config, attr, default_path)


def main(argv: Optional[List[str]] = None) -> int:
    """Point d'entrée CLI pour l'extraction et la fusion des contacts."""
    parser = argparse.ArgumentParser(
        description="Extraction et unification des contacts."
    )
    parser.add_argument("--config", "-c", default="config.ini")
    args, _ = parser.parse_known_args(argv)

    cfg_cls, run_cls = _load_contacts_backend()
    config = cfg_cls(args.config)
    _ensure_fallback_dictionaries(config)
    run_cls(config).run_all()

    final_file: str = getattr(config, "final_contacts_file", "") or getattr(
        config, "contacts_file", ""
    )
    if final_file:
        out_dir: str = os.path.dirname(os.path.abspath(final_file))
        disc_chats: str = os.path.join(out_dir, "discovered_chat_contacts.txt")
        disc_emails: str = os.path.join(out_dir, "discovered_email_contacts.txt")
        sources_dir: str = _resolve_sources_dir(args.config)
        first_names = getattr(config, "known_first_names", set())

        prescanner = ChatContactPrescanner(
            sources_dir=sources_dir,
            discovered_chats_file=disc_chats,
            discovered_emails_file=disc_emails,
            contacts_file=final_file,
            known_first_names=first_names,
        )
        pre_chats, pre_emails = prescanner.prescan_sources()
        if pre_chats > 0 or pre_emails > 0:
            print(f"[PRÉ-SCAN] +{pre_chats} chat(s), +{pre_emails} mail(s).")

        merger = ContactCatalogMerger(
            contacts_file=final_file,
            discovered_chats_file=disc_chats,
            discovered_emails_file=disc_emails,
            known_first_names=first_names,
        )
        added, total = merger.merge_all()
        if added > 0:
            print(f"[FUSION] +{added} contact(s) (total : {total}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
