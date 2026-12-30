# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de non-régression pour les correctifs critiques."""

import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.chat_prescanner import ChatContactPrescanner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import create_document_extractor
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.text_utils import DocumentTextUtils
from tools.restore_transcription_names import TranscriptionNameRestorer


class TestBugfixesRegression(unittest.TestCase):
    """Tests de non-régression pour les correctifs critiques."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_bugfixes_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn, body in (
            ("prenoms.txt", "camille\nmarc\njean\n"),
            ("villes_masquees.txt", "lyon\nherouville-saint-clair\n"),
            ("mots_exclus.txt", "# Ex\n"),
            ("collisions_noms.txt", "# Col\n"),
        ):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f:
                f.write(body)
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_workspace_locations_prescanner_and_restore_names(self) -> None:
        ini_path = self.ctrl.create_workspace("Dossier_Villes")
        cfg = PipelineConfig(ini_path)
        self.assertIn("lyon", cfg.masked_locations)
        runner = DocumentAnonymizationRunner(cfg)
        runner.initialize()
        self.assertIn(
            "[LIEU_MASQUE]", runner.anonymize_text("Rendez-vous prévu à Lyon demain.")
        )
        src_dir = os.path.join(self.tmp_root, "input_documents")
        os.makedirs(src_dir, exist_ok=True)
        with open(
            os.path.join(src_dir, "messages.json"), "w", encoding="utf-8"
        ) as f_js:
            json.dump(
                {
                    "messages": [
                        {
                            "creator": {
                                "name": "Marc Lefevre",
                                "email": "marc.lefevre@exemple.fr",
                            },
                            "created_date": "Monday, June 3, 2024 at 09:00:00 AM UTC",
                            "text": "Bonjour Camille",
                        }
                    ]
                },
                f_js,
            )
        out_dir = os.path.join(self.tmp_root, "output_contacts")
        ac, ae = ChatContactPrescanner(
            src_dir,
            os.path.join(out_dir, "chats.txt"),
            os.path.join(out_dir, "mails.txt"),
            known_first_names={"marc", "camille"},
        ).prescan_sources()
        self.assertGreaterEqual((ac, ae), (1, 1))
        trans_dir = os.path.join(cfg.transcriptions_dir, "2024-06", "Audio")
        os.makedirs(trans_dir, exist_ok=True)
        with open(
            os.path.join(trans_dir, "note_NUMERO_MASQUE.txt"), "w", encoding="utf-8"
        ) as f_tr:
            f_tr.write(
                "========================================\n"
                "AUDIO : Entretien_2024-06-15_Client.mp3\n"
                "----------------------------------------\n[00:01] Bonjour.\n"
            )
        self.assertEqual(TranscriptionNameRestorer(cfg, dry_run=False).run(), 1)
        self.assertTrue(
            os.path.isfile(os.path.join(trans_dir, "Entretien_2024-06-15_Client.txt"))
        )
    def test_audit_incremental_and_cli_commands(self) -> None:
        ini_path = self.ctrl.create_workspace("Dossier_Incremental")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_aud:
            f_aud.write("Marc Lefevre = Marc L.\nMotInutile = M.\n")
        self.ctrl.approve_audit_mask(ini_path, "Marc Lefevre", "Marc L.")
        self.ctrl.exclude_audit_false_positive(ini_path, "MotInutile")
        masked_map, excluded = AuditReviewService.load_audit_decisions(paths)
        self.assertEqual(masked_map.get("marc lefevre"), "Marc L.")
        self.assertIn("motinutile", excluded)
        self.assertEqual(len(self.ctrl.load_audit_candidates(ini_path)), 2)

        with open(
            os.path.join(paths["sources_dir"], "2024-07_rapport.txt"),
            "w",
            encoding="utf-8",
        ) as f_src:
            f_src.write("Rapport AnonVault de Camille Dupont.\n")
        cfg = PipelineConfig(ini_path)
        DocAnonymizerPipelineRunner(config=cfg, prevent_sleep=False).run_extract_only()
        self.assertEqual(
            DocAnonymizerPipelineRunner(
                config=cfg, prevent_sleep=False
            ).run_extract_only(),
            0,
        )
        self.assertIn(
            "--extract-only", self.ctrl.build_cli_command(ini_path, "extract_only")
        )
        runner = DocumentAnonymizationRunner(cfg)
        runner.initialize()
        self.assertIn(
            "[JOUR_MOIS_MASQUES]/2015",
            runner.anonymize_text("Enfant née le 14 juillet 2015 à Lyon."),
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Acte du 31/08/2024"), "2024-08"
        )
        ext = create_document_extractor(enable_ocr=False)
        teams_p: str = os.path.join(self.tmp_root, "teams_ts.json")
        with open(teams_p, "w", encoding="utf-8") as f_t:
            json.dump(
                [
                    {
                        "messageType": "message",
                        "createdDateTime": "2024-10-31T14:05:00Z",
                        "imdisplayname": "Utilisateur_A",
                        "content": "<p>Note</p>",
                    }
                ],
                f_t,
            )
        self.assertEqual(
            next(iter(ext.extract_file(teams_p).documents)).period, "2024-10"
        )


if __name__ == "__main__":
    unittest.main()
