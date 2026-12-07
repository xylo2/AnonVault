# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Point d'entrée du lanceur de tests AnonVault déléguant à tests_runner."""

import argparse
import os
import sys
from typing import List, Optional

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from tests_runner import run_cli  # noqa: E402


def build_arg_parser() -> argparse.ArgumentParser:
    """Construit le parseur CLI exposant les options de TestsRunner."""
    parser = argparse.ArgumentParser(
        description="Lanceur de tests unitaires, audit qualité et couverture AnonVault"
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Insère automatiquement SPDX GPL v3 et docstrings manquantes",
    )
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=None,
        help="Seuil minimal de couverture requis en pourcentage (ex. 85)",
    )
    parser.add_argument(
        "--no-clipboard",
        action="store_true",
        help="Désactive la copie automatique du rapport dans le presse-papiers",
    )
    parser.add_argument(
        "--report-file",
        type=str,
        default=None,
        help="Chemin du fichier texte où enregistrer le rapport de tests",
    )
    parser.add_argument(
        "--coverage-file",
        type=str,
        default=None,
        help="Chemin du fichier où exporter le détail de couverture de code",
    )
    parser.add_argument(
        "--failed-tests",
        type=str,
        default="",
        help="Liste JSON ou noms des tests en échec à relancer en priorité",
    )
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    """Analyse les arguments CLI et délègue l'exécution à tests_runner."""
    os.environ["PYTHONUNBUFFERED"] = "1"
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(line_buffering=True)
    raw_argv: List[str] = list(sys.argv[1:] if argv is None else argv)
    build_arg_parser().parse_known_args(raw_argv)
    if os.environ.get("_ANONVAULT_TESTS_ANNOUNCED") != "1":
        os.environ["_ANONVAULT_TESTS_ANNOUNCED"] = "1"
        print(
            "[ANONVAULT] Démarrage de l'audit qualité, de la découverte des tests "
            "et des workers parallèles (core + gui)...",
            flush=True,
        )
    return run_cli(project_root=ROOT_DIR, argv=raw_argv)


if __name__ == "__main__":
    sys.exit(main())
