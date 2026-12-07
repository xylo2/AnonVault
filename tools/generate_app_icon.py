# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Génère les icônes SVG, PNG et ICO multi-résolutions d'AnonVault."""

import argparse
import os
import sys
from typing import Tuple

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path  # noqa: E402

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.app_icon import (  # noqa: E402
    AppIconGenerator as _KitAppIconGenerator,
)


class AppIconGenerator(_KitAppIconGenerator):
    """Spécialise AppIconGenerator avec le nom de base anonvault_icon."""

    SVG_TEMPLATE: str = _KitAppIconGenerator.DEFAULT_SVG_TEMPLATE

    @classmethod
    def export_icons(
        cls,
        output_dir: str = "assets",
        base_name: str = "anonvault_icon",
        source_image: str = "",
        svg_template: str = "",
    ) -> Tuple[str, str]:
        """Génère <base_name>.svg, <base_name>.png et <base_name>.ico."""
        return super().export_icons(
            output_dir=output_dir,
            base_name=base_name,
            source_image=source_image,
            svg_template=svg_template or cls.SVG_TEMPLATE,
        )


def main() -> int:
    """Point d'entrée CLI pour la génération des icônes d'AnonVault."""
    parser = argparse.ArgumentParser(
        description="Génère l'icône SVG/PNG/ICO d'AnonVault."
    )
    parser.add_argument("--source", default="", help="Image source optionnelle.")
    parser.add_argument("--out-dir", default="assets", help="Dossier cible.")
    args = parser.parse_args()
    png_p, ico_p = AppIconGenerator.export_icons(
        output_dir=args.out_dir, source_image=args.source
    )
    print(f"[OK] Icônes générées :\n - PNG : {png_p}\n - ICO : {ico_p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
