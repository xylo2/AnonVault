# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Crée les raccourcis bureau Windows (.lnk) et Linux (.desktop) avec icône."""

import os
import sys

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path  # noqa: E402

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.desktop_shortcut import (  # noqa: E402
    DesktopShortcutInstaller,
)


def _prepare_cache_busted_ico(assets_dir: str, ico_path: str) -> str:
    """Délègue la copie horodatée SHA-256 à DesktopShortcutInstaller."""
    return DesktopShortcutInstaller.prepare_cache_busted_ico(
        assets_dir=assets_dir, ico_path=ico_path, prefix="anonvault_icon_"
    )


def create_windows_shortcut(desktop_dir: str, ico_path: str) -> str:
    """Crée le raccourci bureau Windows .lnk pointant vers Lancer_Anonymiseur.bat."""
    bat_path: str = os.path.join(ROOT_DIR, "Lancer_Anonymiseur.bat")
    return DesktopShortcutInstaller.create_windows_shortcut(
        desktop_dir=desktop_dir,
        shortcut_name="AnonVault - Pièces protégées",
        target_path=bat_path,
        working_dir=ROOT_DIR,
        ico_path=ico_path,
        description="AnonVault — Pièces protégées",
        ico_prefix="anonvault_icon_",
    )


def create_linux_desktop_entry(desktop_dir: str, png_path: str) -> str:
    """Crée le lanceur bureau Linux .desktop avec son icône PNG."""
    sh_path: str = os.path.join(ROOT_DIR, "Lancer_Anonymiseur.sh")
    return DesktopShortcutInstaller.create_linux_desktop_entry(
        desktop_dir=desktop_dir,
        desktop_slug="anonvault",
        app_name="AnonVault — Pièces protégées",
        exec_path=sh_path,
        working_dir=ROOT_DIR,
        png_path=png_path,
        comment="Extraction et anonymisation locale de pièces confidentielles",
    )


def main() -> int:
    """Point d'entrée CLI pour installer le raccourci bureau d'AnonVault."""
    assets_dir: str = os.path.join(ROOT_DIR, "assets")
    ico_path: str = os.path.join(assets_dir, "anonvault_icon.ico")
    png_path: str = os.path.join(assets_dir, "anonvault_icon.png")
    if not os.path.isfile(ico_path) or not os.path.isfile(png_path):
        from tools.generate_app_icon import AppIconGenerator

        AppIconGenerator.export_icons(output_dir=assets_dir)
    desktop_dir: str = DesktopShortcutInstaller.resolve_desktop_dir()
    created: str = (
        create_windows_shortcut(desktop_dir, ico_path)
        if os.name == "nt"
        else create_linux_desktop_entry(desktop_dir, png_path)
    )
    print(f"[OK] Lanceur avec icône créé : {created}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
