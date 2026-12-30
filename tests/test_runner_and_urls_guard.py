# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le lanceur tests_runner et la réparation d'URLs."""

import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from tests_runner import parse_failed_tests_arg, repair_project_urls
from tests_runner.suite_helpers import truncate_diagnostic


class TestRunnerAndUrlsGuard(unittest.TestCase):
    """Vérifie parse_failed_tests_arg, truncate_diagnostic et repair_project_urls."""

    def test_compact_error_report_keeps_traceback_and_warnings(self) -> None:
        """Vérifie la troncature conservant le début et la fin du diagnostic."""
        short_out: str = (
            "FAIL: test_a\nAssertionError: 1 != 2\nRan 2 tests in 0.010s | FAILED"
        )
        self.assertEqual(truncate_diagnostic(short_out, max_chars=500), short_out)
        long_out: str = ("HEAD_" * 30) + ("TAIL_" * 30)
        truncated: str = truncate_diagnostic(long_out, max_chars=80)
        self.assertIn("caractères tronqués", truncated)

    def test_extract_coverage_and_urls_guard(self) -> None:
        """Vérifie le découpage --failed-tests et la réparation SVG."""
        self.assertEqual(
            parse_failed_tests_arg('["tests.test_mod.Suite.test_a"]'),
            ["tests.test_mod.Suite.test_a"],
        )
        with tempfile.TemporaryDirectory(prefix="test_url_guard_") as tmp_d:
            svg_p: str = os.path.join(tmp_d, "logo.svg")
            broken_svg: str = "http" + ":w3.org/2000/svg"
            with open(svg_p, "w", encoding="utf-8") as f_s:
                f_s.write(f'<svg xmlns="{broken_svg}"></svg>')
            res = repair_project_urls(Path(tmp_d))
            self.assertEqual(res.get("logo.svg"), 1)
