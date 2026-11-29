# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés 100 % hors-GUI sur check_code_rules, DeanonFileIO et WorkflowNavigator."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_dropdown import _hex_to_rgb
from doc_anonymizer.gui_startup_error import run_with_optional_error_dialog
from doc_anonymizer.workflow_navigator import WorkflowNavigator
import tools.check_code_rules as ccr


class TestCoverageBoostModules(unittest.TestCase):
    """Couvre check_code_rules, DeanonFileIO, WorkflowNavigator et startup_error."""

    def test_check_code_rules_audit_and_fix_helpers(self) -> None:
        """Vérifie la détection et la réparation SPDX/docstrings/backticks."""
        with tempfile.TemporaryDirectory(prefix="test_ccr_") as tmp_d:
            bad_py: str = os.path.join(tmp_d, "sample.py")
            with open(bad_py, "w", encoding="utf-8") as f_out:
                f_out.write("def foo():\n    return 1\n")

            with patch.object(ccr, "ROOT_DIR", tmp_d):
                errs_before = ccr.check_file(bad_py, check_docstrings=True)
                self.assertGreaterEqual(len(errs_before), 3)
                self.assertTrue(ccr._auto_insert_missing_docstrings(bad_py))
                self.assertFalse(ccr._auto_insert_missing_docstrings(bad_py))

    def test_deanon_file_io_formats_and_unique_paths(self) -> None:
        """Vérifie unique_dest_path, archive_input_file et export_deanonymized_file."""
        with tempfile.TemporaryDirectory(prefix="test_dfio_") as tmp_d:
            src_f: str = os.path.join(tmp_d, "retour.txt")
            with open(src_f, "w", encoding="utf-8") as f_s:
                f_s.write("Bonjour Camille D.\n")

            arch_dir: str = os.path.join(tmp_d, "archive")
            arch_1: str = DeanonFileIO.archive_input_file(src_f, arch_dir)
            arch_2: str = DeanonFileIO.archive_input_file(src_f, arch_dir)
            self.assertNotEqual(arch_1, arch_2)
            self.assertEqual(DeanonFileIO.archive_input_file(arch_1, arch_dir), arch_1)

            out_dir: str = os.path.join(tmp_d, "nominatif")
            exported: str = DeanonFileIO.export_deanonymized_file(
                arch_1,
                out_dir,
                [{"token": "Camille D.", "proposed": "Camille Dupont", "apply": True}],
                lambda txt, _p: txt.replace("Camille D.", "Camille Dupont"),
            )
            self.assertTrue(exported.endswith("_nominatif.txt"))
            with open(exported, "r", encoding="utf-8") as f_e:
                self.assertIn("Camille Dupont", f_e.read())

    def test_workflow_navigator_and_pure_helpers(self) -> None:
        """Couvre WorkflowNavigator, _hex_to_rgb et run_with_optional_error_dialog."""
        self.assertEqual(_hex_to_rgb("#2563eb"), (37, 99, 235))
        self.assertEqual(_hex_to_rgb("bad"), (255, 255, 255))
        self.assertEqual(run_with_optional_error_dialog(lambda: None, ROOT_DIR, False), 0)

        with patch("doc_anonymizer.gui_startup_error.show_startup_error_dialog") as mock_dlg:
            def _boom() -> None:
                raise RuntimeError("Erreur simulée")

            self.assertEqual(run_with_optional_error_dialog(_boom, ROOT_DIR, True), 1)
            mock_dlg.assert_called_once()

        with tempfile.TemporaryDirectory(prefix="test_nav_") as tmp_d:
            docs_dir: str = os.path.join(tmp_d, "input_documents")
            os.makedirs(docs_dir, exist_ok=True)
            nav = WorkflowNavigator(tmp_d, docs_dir)
            self.assertFalse(nav.has_any_source())
            for fn in ("a.txt", "b.txt"):
                with open(os.path.join(docs_dir, fn), "w", encoding="utf-8") as f_o:
                    f_o.write("Identique\n")
            self.assertTrue(nav.has_any_source())


if __name__ == "__main__":
    unittest.main()
