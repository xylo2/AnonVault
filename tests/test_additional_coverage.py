# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur le contrat d'intégration DocumentExtractor et les outils CLI."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import ExtractionBatchResult
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from contact_normalizer.config_manager import ContactsConfig
from contact_normalizer.inverter import ContactsInverter
from tools.copy_unmasked_transcriptions import UnmaskedTranscriptionCopier
from tools.sync_contacts import ContactsSynchronizer


class TestAdditionalCoverage(unittest.TestCase):
    """Couvre le contrat DocumentExtractionRunner, manual_only et les outils CLI."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_add_cov_")
        with open(
            os.path.join(self.tmp_dir, "prenoms.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("camille\njean\nsophie\nmarc\n")
        with open(
            os.path.join(self.tmp_dir, "contacts.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("Camille Dupont = Camille D.\nMarc Lefevre = Marc L.\n")

        self.ini_path: str = os.path.join(self.tmp_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f_ini:
            f_ini.write(
                "[files]\nfirst_names_file = prenoms.txt\n"
                "deduplicated_output_file = dedup.txt\n"
                "inverted_output_file = inverted_contacts.txt\n"
                "[paths]\nroot_dir = .\nsources_dir = input_documents\n"
                "transcriptions_dir = extracted_texts\n"
                "results_dir = anonymized_results\n"
                "contacts_file = contacts.txt\n"
                "manual_contacts_file = manual_contacts.txt\n"
                "audit_report_file = audits/residual_names_audit.txt\n"
                "audit_copy_file = audits/residual_names_copy.txt\n"
                "[extraction]\nenable_ocr = false\nenable_audio = false\n"
            )
        self.config: PipelineConfig = PipelineConfig(self.ini_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_extraction_runner_delegates_all_whitelists_to_bridge(self) -> None:
        """Vérifie que DocumentExtractionRunner transmet tous les filtres à DocumentExtractor."""
        os.makedirs(self.config.sources_dir, exist_ok=True)
        sample_doc: str = os.path.join(self.config.sources_dir, "piece.docx")
        with open(sample_doc, "wb") as f_d:
            f_d.write(b"PK\x03\x04stub")

        runner = DocumentExtractionRunner(self.config)
        mock_extract = MagicMock(return_value=ExtractionBatchResult())
        runner.doc_extractor.extract_file = mock_extract  # type: ignore[method-assign]

        phones = {"0600000001": "Camille D."}
        emails = {"test1@exemple.invalid"}
        runner.process_single_file(
            sample_doc, phones, emails, set(), set(), set(), set()
        )

        mock_extract.assert_called_once()
        _, kwargs = mock_extract.call_args
        self.assertEqual(kwargs.get("allowed_phones"), phones)
        self.assertEqual(kwargs.get("allowed_emails"), emails)
        self.assertIn("allowed_chat_names", kwargs)
        self.assertIn("allowed_chat_titles", kwargs)

    def test_contacts_inverter_synchronizer_and_fallback_copier(self) -> None:
        """Vérifie ContactsInverter, ContactsSynchronizer et le repli du copieur."""
        c_cfg = ContactsConfig(self.ini_path)
        with open(c_cfg.deduplicated_output_file, "w", encoding="utf-8") as f_dedup:
            f_dedup.write("0601020304=Élodie M.\n0605060708=Alain B.\n")

        self.assertEqual(ContactsInverter(c_cfg).process(), 2)
        synced_dst: str = os.path.join(self.tmp_dir, "sub_sync", "contacts.txt")
        ContactsSynchronizer.merge_and_sync(c_cfg.inverted_output_file, synced_dst)
        self.assertTrue(os.path.isfile(synced_dst))

        trans_dir: str = os.path.join(
            self.config.transcriptions_dir, "2024-07", "Documents"
        )
        os.makedirs(trans_dir, exist_ok=True)
        raw_txt: str = os.path.join(trans_dir, "Compte_rendu_Camille_Dupont.txt")
        with open(raw_txt, "w", encoding="utf-8") as f_tr:
            f_tr.write("Texte original de Camille Dupont.\n")

        out_unmasked: str = os.path.join(self.tmp_dir, "copies_brutes")
        copier = UnmaskedTranscriptionCopier(
            config=self.config,
            output_dir=out_unmasked,
            mapping_file=os.path.join(self.tmp_dir, "absent_mapping.json"),
        )
        copied, missing = copier.copy_from_targets(
            ["2024-07/Documents/Compte_rendu_Camille_D..txt"]
        )
        self.assertEqual((copied, missing), (1, 0))

    def test_manual_only_mode_updates_existing_batches(self) -> None:
        """Vérifie le mode manual_only=True sur des lots déjà générés."""
        batch_dir: str = os.path.join(self.config.results_dir, "batch_01")
        os.makedirs(batch_dir, exist_ok=True)
        lot_file: str = os.path.join(batch_dir, "anonymized_part_001.txt")
        with open(lot_file, "w", encoding="utf-8") as f_lot:
            f_lot.write("Rendez-vous confirmé avec OrganismeSecretDemain.\n")

        with open(self.config.manual_contacts_file, "w", encoding="utf-8") as f_man:
            f_man.write("OrganismeSecretDemain = ORGANISME_01\n")

        DocumentAnonymizationRunner(
            self.config, manual_only=True
        ).run_on_existing_results()
        with open(lot_file, "r", encoding="utf-8") as f_lot:
            updated: str = f_lot.read()
        self.assertIn("ORGANISME_01", updated)
        self.assertNotIn("OrganismeSecretDemain", updated)
