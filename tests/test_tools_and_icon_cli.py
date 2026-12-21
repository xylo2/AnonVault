# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour les outils CLI (complétion contacts, icônes, URLs, runner)."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR in sys.path:
    sys.path.remove(ROOT_DIR)
sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig  # noqa: E402
from tools.complete_manual_contacts import ManualContactsAutoCompleter  # noqa: E402
from tools import fix_docs_and_svg_urls as fix_urls  # noqa: E402
from tools.generate_app_icon import AppIconGenerator  # noqa: E402
from tools import run_tests_clip  # noqa: E402


class TestToolsAndIconCli(unittest.TestCase):
    """Vérifie le comportement réel des scripts utilitaires de maintenance."""

    def test_manual_contacts_autocompleter_handles_all_formats(self) -> None:
        """Complète e-mails, téléphones, noms inversés, composés et dry-run."""
        with tempfile.TemporaryDirectory() as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            man_p: str = os.path.join(tmp_d, "manual.txt")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\nmanual_contacts_file = manual.txt\n"
                )
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\njean-luc\n")
            with open(man_p, "w", encoding="utf-8") as f_m:
                f_m.write(
                    "Camille Dupont = Camille D.\n"
                    "test1@exemple.invalid = \n"
                    "06 00 00 00 01 = \n"
                    "Valmont Camille = \n"
                    "Jean-Luc De La Tour = \n"
                    "SocieteExemple = \n"
                )
            cfg = PipelineConfig(ini_p)
            dry_done, total = ManualContactsAutoCompleter(cfg, dry_run=True).process()
            self.assertEqual((dry_done, total), (5, 6))

            real_done, _ = ManualContactsAutoCompleter(cfg, dry_run=False).process()
            self.assertEqual(real_done, 5)
            with open(man_p, "r", encoding="utf-8") as f_out:
                content: str = f_out.read()
            self.assertIn("test1@exemple.invalid = Contact_Mail_001", content)
            self.assertIn("06 00 00 00 01 = Contact_Tel_002", content)
            self.assertIn("Valmont Camille = Camille V.", content)
            self.assertIn("Jean-Luc De La Tour = Jean-Luc T.", content)
    def test_icon_generator_url_fixer_and_tests_runner_cli(self) -> None:
        """Vérifie le détourage d'icône, la réparation SVG/MD et run_tests_clip."""
        with tempfile.TemporaryDirectory() as tmp_d:
            src_png: str = os.path.join(tmp_d, "raw_logo.png")
            AppIconGenerator.render_vector_icon(64).save(src_png, format="PNG")
            png_out, ico_out = AppIconGenerator.export_icons(
                output_dir=os.path.join(tmp_d, "out"),
                source_image=src_png,
            )
            self.assertTrue(os.path.isfile(png_out))
            self.assertTrue(os.path.isfile(ico_out))

            self.assertEqual(fix_urls.main(), 0)

            with patch.object(
                sys, "argv", ["run_tests_clip.py", "--no-clipboard"]
            ), patch(
                "tools.run_tests_clip.run_cli", return_value=0
            ) as mock_cli:
                rc: int = run_tests_clip.main()
                self.assertEqual(rc, 0)
                mock_cli.assert_called_once()
