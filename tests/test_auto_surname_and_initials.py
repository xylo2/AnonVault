# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour les civilités, noms collés OCR et adresses multilingues."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig


class TestAutoSurnameAndInitials(unittest.TestCase):
    """Vérifie la détection contextuelle des civilités et adresses."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_auto_sur_")
        with open(
            os.path.join(self.tmp_dir, "prenoms.txt"), "w", encoding="utf-8"
        ) as f_p:
            f_p.write("camille\nmarc\nsophie\n")
        with open(
            os.path.join(self.tmp_dir, "contacts.txt"), "w", encoding="utf-8"
        ) as f_c:
            f_c.write("Camille Dupont = Camille D.\n")
        ini_p: str = os.path.join(self.tmp_dir, "config.ini")
        with open(ini_p, "w", encoding="utf-8") as f_i:
            f_i.write(
                "[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n"
            )
        self.config = PipelineConfig(ini_p)
        self.runner = DocumentAnonymizationRunner(self.config)
        self.runner.initialize()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_auto_extracted_surnames_and_glued_ocr(self) -> None:
        """Vérifie le masquage des noms précédés d'une civilité française."""
        sample: str = "Rendez-vous avec M. Valmont et Mme Delacroix."
        out: str = self.runner.anonymize_text(sample)
        self.assertNotIn("Valmont", out)
        self.assertNotIn("Delacroix", out)

    def test_english_and_portuguese_titles_and_streets(self) -> None:
        """Vérifie les civilités anglaises/portugaises et les rues latines."""
        sample: str = "Meeting with Mrs. Henderson at 42 Baker Street, and Dra. Oliveira at Rua Augusta 15."
        out: str = self.runner.anonymize_text(sample)
        self.assertIn("Mrs. H.", out)
        self.assertIn("Dra. O.", out)
        self.assertIn("[ADRESSE_MASQUEE]", out)
