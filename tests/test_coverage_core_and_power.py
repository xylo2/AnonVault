# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés de SystemSleepInhibitor, AuditReviewService, Deanon et Cleaner."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.metadata_cleaner import MetadataCleaner
from desktop_app_kit.power_manager import SystemSleepInhibitor
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestCoverageCoreAndPower(unittest.TestCase):
    """Couvre les branches système et utilitaires métier non encore exécutées."""

    def test_power_manager_windows_path(self) -> None:
        """Simule l'activation et la libération de veille sous Windows."""
        calls: list[int] = []

        class _FakeKernel32:
            def SetThreadExecutionState(self, flags: object) -> int:
                calls.append(int(getattr(flags, "value", 0)))
                return 1

        fake_dll = type("FakeDll", (), {"kernel32": _FakeKernel32()})()
        with patch("os.name", "nt"), patch("ctypes.windll", fake_dll, create=True):
            with SystemSleepInhibitor(enabled=True, refresh_interval=0.05) as inh:
                self.assertTrue(inh._win_active)
            self.assertFalse(inh._win_active)
            self.assertGreaterEqual(len(calls), 2)

    def test_power_manager_linux_path(self) -> None:
        """Simule l'activation et la libération de veille sous Linux."""
        events: list[str] = []

        class _FakeProc:
            def terminate(self) -> None:
                events.append("terminate")

            def wait(self, timeout: float = 0) -> int:
                events.append("wait")
                return 0

        with (
            patch("os.name", "posix"),
            patch("sys.platform", "linux"),
            patch("shutil.which", return_value="/usr/bin/systemd-inhibit"),
            patch("subprocess.Popen", return_value=_FakeProc()),
        ):
            with SystemSleepInhibitor(enabled=True) as inh_lin:
                self.assertTrue(inh_lin.enabled)
                self.assertIsNotNone(inh_lin._linux_proc)
            self.assertIsNone(inh_lin._linux_proc)
            self.assertEqual(events, ["terminate", "wait"])
    def test_audit_review_occurrences_and_decisions(self) -> None:
        """Vérifie le comptage d'audit, les extraits contextuels et les décisions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Audit_Occ")
            paths = wm.resolve_workspace_paths(ini_p)
            sub_dir = os.path.join(paths["transcriptions_dir"], "2026-03", "Documents")
            os.makedirs(sub_dir, exist_ok=True)
            txt_p = os.path.join(sub_dir, "piece_test.txt")
            with open(txt_p, "w", encoding="utf-8") as f_t:
                f_t.write(
                    "Ligne 1\nPaul Martin a signé le contrat.\nPaul Martin confirme.\n"
                )

            self.assertEqual(
                AuditReviewService.count_candidate_occurrences(paths, "Paul Martin"), 2
            )
            occs = AuditReviewService.load_audit_occurrences(
                paths, "Paul Martin", alias="Paul M."
            )
            self.assertEqual(len(occs), 2)
            AuditReviewService.approve_audit_mask(paths, "Paul Martin", "Paul M.")
            AuditReviewService.exclude_audit_false_positive(paths, "Contrat Signe")
            masked_map, excluded = AuditReviewService.load_audit_decisions(paths)
            self.assertEqual(masked_map.get("paul martin"), "Paul M.")
            self.assertEqual(excluded, {"contrat", "signe"})

    def test_audit_resolve_ai_cited_pieces(self) -> None:
        """Vérifie la résolution des pièces citées par l'IA depuis mapping.json."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Audit_Cited")
            paths = wm.resolve_workspace_paths(ini_p)
            sub_dir = os.path.join(paths["transcriptions_dir"], "2026-03", "Documents")
            os.makedirs(sub_dir, exist_ok=True)
            txt_p = os.path.join(sub_dir, "piece_test.txt")
            with open(txt_p, "w", encoding="utf-8") as f_t:
                f_t.write("Contenu de pièce.\n")

            with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
                json.dump(
                    {
                        "files": {
                            "2026-03/Documents/piece_test.txt": {
                                "extracted_file": txt_p,
                                "original_source_file": "",
                            }
                        }
                    },
                    f_m,
                )
            cited = AuditReviewService.resolve_ai_cited_pieces_details(
                paths, "Voir `2026-03/Documents/piece_test.txt`."
            )
            self.assertEqual(len(cited), 1)
            self.assertIn("piece_test.txt", str(next(iter(cited))))

    def test_deanon_file_io_and_metadata_cleaner(self) -> None:
        """Vérifie l'archivage, l'export nominatif et l'inspection de métadonnées."""
        with tempfile.TemporaryDirectory() as tmpdir:
            raw_ai = os.path.join(tmpdir, "retour_ia.txt")
            with open(raw_ai, "w", encoding="utf-8") as f_ai:
                f_ai.write("Analyse pour Paul M.\n")
            arch = DeanonFileIO.archive_input_file(raw_ai, os.path.join(tmpdir, "arch"))
            self.assertTrue(os.path.isfile(arch))
            nom_out = DeanonFileIO.export_deanonymized_file(
                arch,
                os.path.join(tmpdir, "nom"),
                [],
                lambda txt, _p: txt.replace("Paul M.", "Paul Martin"),
            )
            self.assertTrue(nom_out.endswith("_nominatif.txt"))
            self.assertIn("Paul Martin", DeanonFileIO.read_document_text(nom_out))
            self.assertEqual(MetadataCleaner.inspect_file(raw_ai)["findings"], [])


if __name__ == "__main__":
    unittest.main()
