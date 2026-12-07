# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont vers desktop_app_kit.startup_error pour les erreurs de démarrage."""

import os
from typing import Callable
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.startup_error import (  # noqa: E402
    run_with_optional_error_dialog as _kit_run_with_dialog,
    show_startup_error_dialog as _kit_show_error_dialog,
)

_APP_TITLE: str = "AnonVault — Pièces protégées"


def _resolve_icon_path(root_dir: str) -> str:
    """Retourne le chemin vers l'icône Windows d'AnonVault."""
    return os.path.join(root_dir, "assets", "anonvault_icon.ico")


def show_startup_error_dialog(
    exc: BaseException, details: str, root_dir: str
) -> None:
    """Affiche la fenêtre d'erreur critique de démarrage via DesktopAppKit."""
    _kit_show_error_dialog(
        exc,
        details,
        app_title=_APP_TITLE,
        ico_path=_resolve_icon_path(root_dir),
    )


def run_with_optional_error_dialog(
    app_loop_fn: Callable[[], None],
    root_dir: str,
    enable_gui_errors: bool = False,
) -> int:
    """Exécute la boucle principale avec capture optionnelle d'erreurs GUI."""
    return _kit_run_with_dialog(
        app_loop_fn,
        enable_gui_errors=enable_gui_errors,
        app_title=_APP_TITLE,
        ico_path=_resolve_icon_path(root_dir),
    )
