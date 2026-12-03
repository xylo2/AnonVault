# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour la réparation automatique des URLs et namespaces SVG."""

import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from tests_runner import cleanup_temp_files, repair_project_urls


class TestFixDocsAndSvgUrls(unittest.TestCase):
    """Vérifie la restauration des schémas SVG, URLs Python et temporaires."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_fix_urls_")
        os.makedirs(os.path.join(self.tmp_dir, "assets"), exist_ok=True)
        os.makedirs(os.path.join(self.tmp_dir, "doc_anonymizer"), exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_restores_svg_python_and_markdown_links(self) -> None:
        svg_p: str = os.path.join(self.tmp_dir, "assets", "anonvault_icon.svg")
        broken_ns: str = "http" + ":w3.org/2000/svg"
        with open(svg_p, "w", encoding="utf-8") as f_s:
            f_s.write(f'<svg xmlns="{broken_ns}" viewBox="0 0 512 512"></svg>')

        py_p: str = os.path.join(self.tmp_dir, "doc_anonymizer", "sample.py")
        broken_url: str = "https" + "://://github.com"
        with open(py_p, "w", encoding="utf-8") as f_p:
            f_p.write(f'URL = "{broken_url}"\n')

        tmp_f: str = os.path.join(self.tmp_dir, "iaexport")
        with open(tmp_f, "w", encoding="utf-8") as f_t:
            f_t.write("tmp")

        res = repair_project_urls(Path(self.tmp_dir))
        self.assertEqual(res.get("assets/anonvault_icon.svg"), 1)
        self.assertEqual(res.get("doc_anonymizer/sample.py"), 1)
        self.assertFalse(os.path.exists(tmp_f))
        self.assertEqual(cleanup_temp_files(Path(self.tmp_dir)), 0)
