# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests du runner parallèle, des règles de code et des réparations d'URLs."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import tools.run_tests_clip as rtc


class TestRunnerAndUrlsGuard(unittest.TestCase):
    """Vérifie le compactage des erreurs avec traceback, couverture et URLs."""

    def test_compact_error_report_keeps_traceback_and_warnings(self) -> None:
        raw_out: str = (
            "======================================================================\n"
            "ERROR: test_one (tests.test_demo.Suite)\n"
            "----------------------------------------------------------------------\n"
            "Traceback (most recent call last):\n"
            f'  File "{os.path.join(ROOT_DIR, "tools", "run_tests_clip.py")}", line 10, in demo\n'
            "    raise ValueError('boom')\n"
            "ValueError: boom_identique\n"
            "======================================================================\n"
            "ERROR: test_two (tests.test_demo.Suite)\n"
            "----------------------------------------------------------------------\n"
            "Traceback (most recent call last):\n"
            f'  File "{os.path.join(ROOT_DIR, "tools", "run_tests_clip.py")}", line 10, in demo\n'
            "    raise ValueError('boom')\n"
            "ValueError: boom_identique\n"
            "----------------------------------------------------------------------\n"
            "Ran 2 tests in 0.01s\n\n"
            "FAILED (errors=2)\n"
            "doc_anonymizer/a.py:5: ResourceWarning: unclosed file\n"
        )
        compacted: str = rtc.compact_error_report(raw_out)
        self.assertIn("ERROR: test_one (tests.test_demo.Suite)", compacted)
        self.assertIn("ValueError: boom_identique", compacted)
        self.assertIn("[DOUBLON] ERROR: test_two", compacted)
        self.assertIn("Ran 2 tests in 0.01s | FAILED (errors=2)", compacted)
        self.assertIn("WARNING: doc_anonymizer/a.py:5: ResourceWarning", compacted)

    def test_extract_coverage_and_urls_guard(self) -> None:
        cov_txt: str = rtc.extract_coverage_section("COUVERTURE GLOBALE | 92.5%\ndoc_anonymizer/b.py | 85.0% | 17/20\n")
        self.assertIn("COUVERTURE GLOBALE : 92.5%", cov_txt)
        with patch.object(rtc, "_check_code_rules", return_value=1):
            self.assertEqual(rtc.main(["--module", "tests.test_cleanup_duplicate_dir"]), 1)
        with tempfile.TemporaryDirectory() as tmp_d:
            tmp_art: str = os.path.join(tmp_d, "iaexport")
            with open(tmp_art, "w", encoding="utf-8") as f_t:
                f_t.write("tmp")
            with patch.object(rtc, "ROOT_DIR", tmp_d):
                rtc._auto_fix_urls_and_svg()
            self.assertFalse(os.path.exists(tmp_art))
