# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés mono-thread sur core_utils, DeanonFileIO et WorkflowNavigator."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.core_utils import SharedCoreUtils
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.workflow_navigator import WorkflowNavigator
import tools.check_code_rules as ccr


class TestCoverageBoostModules(unittest.TestCase):
    """Couvre core_utils, DeanonFileIO, check_code_rules et WorkflowNavigator."""

    def test_shared_core_utils_and_deanon_file_io(self) -> None:
        """Couvre normalisation, durée, écriture atomique et DeanonFileIO."""
        self.assertEqual(SharedCoreUtils.strip_accents("Éléonore"), "Eleonore")
        self.assertEqual(SharedCoreUtils.normalize_compact_text("  A,  B! "), "a b")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("+33 6 12 34 56 78"), "0612345678")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("0033612345678"), "0612345678")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("06.12.34.56.78"), "0612345678")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("123"), "")
        self.assertEqual(SharedCoreUtils.normalize_email_alias("User+Tag@Ex.FR "), "user@ex.fr")
        self.assertEqual(SharedCoreUtils.normalize_email_alias("sans_arobase"), "sans_arobase")
        self.assertEqual(SharedCoreUtils.normalize_identifier("06 12 34 56 78"), "0612345678")
        self.assertEqual(SharedCoreUtils.format_duration(12.3), "12.3s")
        self.assertEqual(SharedCoreUtils.format_duration(125.0), "2 min 5s")
        self.assertEqual(SharedCoreUtils.format_duration(3725.0), "1 h 02 min 5s")
        self.assertEqual(SharedCoreUtils.load_first_names_set(""), set())
        self.assertTrue(SharedCoreUtils.resolve_config_path("x.ini", ROOT_DIR).endswith("x.ini"))

        with tempfile.TemporaryDirectory(prefix="test_boost_") as tmp_d:
            target_f: str = os.path.join(tmp_d, "atomique.txt")
            SharedCoreUtils.atomic_write_text(target_f, "v1")
            with patch("time.sleep"), patch("os.replace", side_effect=PermissionError("verrou")):
                SharedCoreUtils.atomic_write_text(target_f, "v2")
            with open(target_f, "r", encoding="utf-8") as f_in:
                self.assertEqual(f_in.read(), "v2")

            bad_py: str = os.path.join(tmp_d, "sample.py")
            with open(bad_py, "w", encoding="utf-8") as f_py:
                f_py.write("def foo():\n    return 1\n")
            with patch.object(ccr, "ROOT_DIR", tmp_d):
                self.assertGreaterEqual(len(ccr.check_file(bad_py, True)), 3)
                self.assertTrue(ccr._auto_insert_missing_docstrings(bad_py))
                self.assertFalse(ccr._auto_insert_missing_docstrings(bad_py))

            src_f: str = os.path.join(tmp_d, "retour.txt")
            with open(src_f, "w", encoding="utf-8") as f_s:
                f_s.write("Bonjour Camille D.\n")
            arch_dir: str = os.path.join(tmp_d, "archive")
            arch_1: str = DeanonFileIO.archive_input_file(src_f, arch_dir)
            arch_2: str = DeanonFileIO.archive_input_file(src_f, arch_dir)
            self.assertNotEqual(arch_1, arch_2)
            self.assertEqual(DeanonFileIO.archive_input_file(arch_1, arch_dir), arch_1)
            self.assertEqual(DeanonFileIO.build_nominative_filename("a_nominatif.txt"), "a_nominatif.txt")

            docs_dir: str = os.path.join(tmp_d, "input_documents")
            os.makedirs(docs_dir, exist_ok=True)
            nav = WorkflowNavigator(tmp_d, docs_dir)
            self.assertFalse(nav.has_any_source())
            with open(os.path.join(docs_dir, "a.txt"), "w", encoding="utf-8") as f_o:
                f_o.write("Contenu\n")
            self.assertTrue(nav.has_any_source())
            self.assertEqual(nav.get_cached_summary()["active_steps"], ["documents", "filters_hub", "preview_export"])


if __name__ == "__main__":
    unittest.main()
