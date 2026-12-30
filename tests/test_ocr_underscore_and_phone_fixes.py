# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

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


class TestOcrUnderscoreAndPhoneFixes(unittest.TestCase):
    """Vérifie le masquage des underscores dans les chemins, titres collés et téléphones."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_ocr_fixes_")
        with open(
            os.path.join(self.tmp_dir, "prenoms.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("camille\nleo\nléo\nsophie\nclaire\nmarc\n")
        with open(
            os.path.join(self.tmp_dir, "contacts.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("06 11 22 33 44=Camille D.\n")

        self.ini_path: str = os.path.join(self.tmp_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f_ini:
            f_ini.write(
                "[files]\nfirst_names_file = prenoms.txt\n"
                "[paths]\nroot_dir = .\nsources_dir = input_documents\n"
                "transcriptions_dir = extracted_texts\nresults_dir = anonymized_results\n"
                "contacts_file = contacts.txt\n"
                "audit_report_file = audits/residual_names_audit.txt\n"
                "audit_copy_file = audits/residual_names_copy.txt\n"
            )
        self.config: PipelineConfig = PipelineConfig(self.ini_path)
        self.runner: DocumentAnonymizationRunner = DocumentAnonymizationRunner(
            self.config
        )
        self.runner.initialize()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_underscore_filenames_and_glued_titles(self) -> None:
        """Vérifie le masquage des chemins avec underscores et titres OCR collés."""
        sample: str = (
            "extracted_texts\\2024-08\\Audio\\Léo_Valmont_20240801.txt\n"
            "extracted_texts\\2024-08\\Audio\\Sophie_VALMONT_20240802.txt\n"
            "Consultation DocteurLamotte et DrClaireMERCIER puis DUPONT DE TOUR Marc."
        )
        out: str = self.runner.anonymize_text(sample)
        self.assertNotIn("Valmont", out)
        self.assertIn("Léo_V.", out)
        self.assertIn("Sophie_V.", out)
        self.assertIn("Docteur L.", out)
        self.assertIn("Dr Claire M.", out)

    def test_whisper_comma_and_slash_phones(self) -> None:
        """Vérifie le masquage des numéros dictés avec virgules ou slashs."""
        sample: str = (
            "Appelez au 06, 11, 22, 33, 44 ou au 06/55/66/77/88 ou 01 23456789."
        )
        out: str = self.runner.anonymize_text(sample)
        self.assertIn("Camille D.", out)
        self.assertIn("TEL_001", out)
        self.assertIn("TEL_002", out)
