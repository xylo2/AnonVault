# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Amorçage centralisé des chemins des dépôts frères locaux dans sys.path."""

import importlib.util
import os
import sys
from typing import Dict, List, Tuple

_PROJECT_ROOT: str = os.path.realpath(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)
_WORKSPACE_PARENT: str = os.path.realpath(os.path.dirname(_PROJECT_ROOT))

SIBLING_PACKAGES: Dict[str, str] = {
    "DesktopAppKit": "desktop_app_kit",
    "TextAnonymizer": "text_anonymizer",
    "DocumentExtractor": "document_extractor",
    "ContactsNormalizer": "contact_normalizer",
    "AudioTranscriber": "audio_transcriber",
    "TestsRunner": "tests_runner",
}


def resolve_sibling_paths(repo_name: str) -> List[str]:
    """Retourne les répertoires importables existants d'un dépôt frère."""
    repo_dir: str = os.path.realpath(os.path.join(_WORKSPACE_PARENT, repo_name))
    candidates: Tuple[str, ...] = (
        os.path.join(repo_dir, "src"),
        repo_dir,
    )
    found: List[str] = [os.path.realpath(p) for p in candidates if os.path.isdir(p)]
    if found:
        return found
    pkg_name: str = SIBLING_PACKAGES.get(repo_name, "")
    if pkg_name:
        spec = importlib.util.find_spec(pkg_name)
        if spec and spec.submodule_search_locations:
            pkg_dir: str = os.path.realpath(list(spec.submodule_search_locations)[0])
            return [pkg_dir, os.path.dirname(pkg_dir)]
    return []


def ensure_sibling_path(repo_name: str, purge_cached_module: bool = False) -> List[str]:
    """Ajoute en tête de sys.path les dossiers src/racine d'un dépôt frère."""
    added: List[str] = []
    for cand in reversed(resolve_sibling_paths(repo_name)):
        if cand in sys.path:
            sys.path.remove(cand)
        sys.path.insert(0, cand)
        added.append(cand)
    pkg_name: str = SIBLING_PACKAGES.get(repo_name, "")
    if purge_cached_module and added and pkg_name and pkg_name in sys.modules:
        del sys.modules[pkg_name]
    return added


def ensure_all_sibling_paths() -> None:
    """Enregistre l'ensemble des dépôts frères locaux dans sys.path."""
    for repo_name in SIBLING_PACKAGES:
        ensure_sibling_path(repo_name, purge_cached_module=False)
