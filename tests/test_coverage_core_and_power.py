# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés de SystemSleepInhibitor, AuditReviewService, Deanon et Cleaner."""

import json
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.metadata_cleaner import MetadataCleaner
from doc_anonymizer.power_manager import SystemSleepInhibitor
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestCoverageCoreAndPower(unittest.TestCase):
    """Couvre les branches système et utilitaires métier non encore exécutées."""

    def test_power_manager_windows_and_linux_paths(self) -> None:
        """Simule l'activation et la libération de veille sous Windows et Linux."""
        with patch("os.name", "nt"):
            fake_k32 = MagicMock()
            fake_k32.SetThreadExecutionState.return_value = 1
            with patch("ctypes.windll", create=True) as mock_dll:
                mock_dll.kernel32 = fake_k32
                with SystemSleepInhibitor(enabled=True, refresh_interval=0.05) as inh:
                    self.assertTrue(inh._win_active)
                self.assertFalse(inh._win_active)

        with patch("os.name", "posix"), patch("sys.platform", "linux"):
            with patch("shutil.which", return_value="/usr/bin/systemd-inhibit"):
                fake_proc = MagicMock()
                with patch("subprocess.Popen", return_value=fake_proc):
                    with SystemSleepInhibitor(enabled=True) as inh_lin:
                        self.assertIsNotNone(inh_lin._linux_proc)
                    fake_proc.terminate.assert_called_once()

    def test_audit_review_deanon_io_and_metadata(self) -> None:
        """Vérifie le comptage d'audit, la résolution IA, DeanonFileIO et MetadataCleaner."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Audit_Cov")
            paths = wm.resolve_workspace_paths(ini_p)
            sub_dir = os.path.join(paths["transcriptions_dir"], "2026-03", "Documents")
            os.makedirs(sub_dir, exist_ok=True)
            txt_p = os.path.join(sub_dir, "piece_test.txt")
            with open(txt_p, "w", encoding="utf-8") as f_t:
                f_t.write("Ligne 1\nPaul Martin a signé le contrat.\nPaul Martin confirme.\n")

            self.assertEqual(AuditReviewService.count_candidate_occurrences(paths, "Paul Martin"), 2)
            occs = AuditReviewService.load_audit_occurrences(paths, "Paul Martin", alias="Paul M.")
            self.assertEqual(len(occs), 2)
            AuditReviewService.approve_audit_mask(paths, "Paul Martin", "Paul M.")
            AuditReviewService.exclude_audit_false_positive(paths, "Contrat Signe")

            with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
                json.dump({"files": {"2026-03/Documents/piece_test.txt": {"extracted_file": txt_p, "original_source_file": ""}}}, f_m)
            cited = AuditReviewService.resolve_ai_cited_pieces_details(paths, "Voir `2026-03/Documents/piece_test.txt`.")
            self.assertEqual(len(cited), 1)

            raw_ai = os.path.join(tmpdir, "retour_ia.txt")
            with open(raw_ai, "w", encoding="utf-8") as f_ai:
                f_ai.write("Analyse pour Paul M.\n")
            arch = DeanonFileIO.archive_input_file(raw_ai, os.path.join(tmpdir, "arch"))
            self.assertTrue(os.path.isfile(arch))
            nom_out = DeanonFileIO.export_deanonymized_file(
                arch, os.path.join(tmpdir, "nom"), [], lambda txt, _p: txt.replace("Paul M.", "Paul Martin")
            )
            self.assertTrue(nom_out.endswith("_nominatif.txt"))
            self.assertEqual(MetadataCleaner.inspect_file(raw_ai)["findings"], [])


if __name__ == "__main__":
    unittest.main()
