# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés de WorkspaceManager, ConfigManager, PipelineRunner et doublons."""

import os
import tempfile
import threading
import unittest
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.pipeline_pool_helpers import (
    emit_live_stats,
    register_extracted_mapping,
    save_extraction_dashboard_state,
)
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestPipelineAndWorkspaceCoverage(unittest.TestCase):
    """Couvre la gestion des dossiers, la configuration et l'ordonnancement."""

    def test_workspace_manager_lifecycle_and_ini_repair(self) -> None:
        """Vérifie création, listage, mémorisation et résolution des chemins INI."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            self.assertEqual(wm.list_workspaces(), [])
            self.assertEqual(wm.get_last_opened_workspace(), "")

            ini_p = wm.create_workspace("Affaire_Alpha")
            self.assertTrue(os.path.isfile(ini_p))
            self.assertEqual(wm.get_last_opened_workspace(), os.path.abspath(ini_p))
            self.assertEqual(len(wm.list_workspaces()), 1)

            with self.assertRaises(ValueError):
                wm.create_workspace("Affaire_Alpha")
            with self.assertRaises(ValueError):
                wm.create_workspace("   ")

            paths = wm.resolve_workspace_paths(ini_p)
            self.assertTrue(paths["sources_dir"].endswith("input_documents"))

            dup1 = os.path.join(paths["sources_dir"], "a.txt")
            dup2 = os.path.join(paths["sources_dir"], "b.txt")
            for p in (dup1, dup2):
                with open(p, "w", encoding="utf-8") as f_d:
                    f_d.write("contenu identique strict")
            dups = DuplicateFilesManager(paths).find_duplicate_items()
            self.assertEqual(len(dups), 2)
            kept, ign = DuplicateFilesManager(paths).save_selection(dups)
            self.assertEqual((kept, ign), (1, 1))

    def test_pipeline_runner_extract_and_anonymize_end_to_end(self) -> None:
        """Exécute run_extract_only et run_anonymize_only sur un dossier réel."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Pipeline")
            paths = wm.resolve_workspace_paths(ini_p)
            src_txt = os.path.join(paths["sources_dir"], "note_2026-03-10.txt")
            with open(src_txt, "w", encoding="utf-8") as f_s:
                f_s.write(
                    "Entretien avec Camille Dupont le 10/03/2026 (06 12 34 56 78).\n"
                )

            cfg = PipelineConfig(ini_p)
            cfg.enable_ocr = False
            cfg.enable_audio = False
            runner = DocAnonymizerPipelineRunner(config=cfg, prevent_sleep=False)
            gen = runner.run_extract_only(force_ocr_and_audio=False)
            self.assertGreaterEqual(gen, 1)

            runner.run_anonymize_only(reset_results=True)
            anon = DocumentAnonymizationRunner(config=cfg)
            self.assertTrue(anon.initialize())
            emit_live_stats(anon, extracted_override=gen)
            save_extraction_dashboard_state(cfg, [], gen)
            register_extracted_mapping(cfg)

            ext = DocumentExtractionRunner(config=cfg, stop_event=threading.Event())
            self.assertGreaterEqual(ext.get_worker_count(), 1)
            self.assertFalse(ext.enable_ocr)
            self.assertFalse(ext.enable_audio)


if __name__ == "__main__":
    unittest.main()
