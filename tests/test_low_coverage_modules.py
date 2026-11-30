# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur power_manager, core_utils, completer et générateur PDF."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT_DIR), "ContactsNormalizer", "src"))

from common.core_utils import SharedCoreUtils
from contact_normalizer.geo_data import FrenchGeoCatalog
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.power_manager import SystemSleepInhibitor
from tools.complete_manual_contacts import ManualContactsAutoCompleter
from tools.generate_pdf_guide import MarkdownPdfConverter


class TestLowCoverageModules(unittest.TestCase):
    """Couvre power_manager, core_utils, completer et PDF sans doublon DocumentExtractor."""

    def setUp(self) -> None:
        self.test_dir: str = tempfile.mkdtemp(prefix="test_low_cov_")
        self.ini_path: str = os.path.join(self.test_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f:
            f.write("[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\nmanual_contacts_file = contacts_manuels.txt\n")
        with open(os.path.join(self.test_dir, "prenoms.txt"), "w", encoding="utf-8") as f:
            f.write("jean\nmarie\naurelien\n")
        self.config: PipelineConfig = PipelineConfig(self.ini_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_power_manager_and_core_utils_branches(self) -> None:
        """Vérifie SystemSleepInhibitor, SharedCoreUtils et FrenchGeoCatalog."""
        fake_kernel32 = MagicMock()
        fake_kernel32.SetThreadExecutionState.side_effect = list((0, 1))
        with patch.object(os, "name", "nt"), patch("ctypes.windll", create=True) as mock_windll:
            mock_windll.kernel32 = fake_kernel32
            inh = SystemSleepInhibitor(enabled=True, refresh_interval=10.0)
            self.assertEqual(inh._apply_windows_state(), 1)
            SharedCoreUtils.prevent_sleep(True)
            SharedCoreUtils.prevent_sleep(False)

        locs_file: str = os.path.join(self.test_dir, "villes.txt")
        with open(locs_file, "w", encoding="utf-8") as f_l:
            f_l.write("# Commentaire\nHérouville-Saint-Clair\nCaen\n")
        self.assertIn("caen", SharedCoreUtils.load_locations_set(locs_file))
        self.assertEqual(SharedCoreUtils.normalize_token("  Été! "), "ete")
        self.assertEqual(SharedCoreUtils.normalize_identifier(""), "")
        self.assertIn("villagetest", FrenchGeoCatalog.build_normalized_set({"Village-Test"}))

    def test_manual_completer_and_pdf_guide_markdown(self) -> None:
        """Vérifie la complétion automatique des contacts et la génération PDF."""
        with open(self.config.manual_contacts_file, "w", encoding="utf-8") as f_m:
            f_m.write("Dupont Jean = \ncontact.test@exemple.fr = \n06 11 22 33 44 = \n")
        self.assertEqual(ManualContactsAutoCompleter(self.config, dry_run=False).process(), (3, 3))

        fence: str = chr(96) * 3
        rich_md: str = os.path.join(self.test_dir, "complet.md")
        rich_pdf: str = os.path.join(self.test_dir, "complet.pdf")
        with open(rich_md, "w", encoding="utf-8") as f_md:
            f_md.write(f"# Titre 1\n- Puce 1\n1. Étape 1\n{fence}python\nx = 1\n{fence}\n")
        MarkdownPdfConverter.convert(md_path=rich_md, pdf_path=rich_pdf, footer_label="DocTest")
        self.assertTrue(os.path.exists(rich_pdf))
