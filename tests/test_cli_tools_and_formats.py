# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests d'intégration pour les formats ODT/RTF, la réversibilité et les outils CLI."""

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from tools.generate_pdf_guide import MarkdownPdfConverter


class TestCliToolsAndFormats(unittest.TestCase):
    """Vérifie ODT, RTF, réversibilité et les utilitaires CLI."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_cli_fmt_")
        self.src_dir: str = os.path.join(self.tmp_dir, "input_documents")
        os.makedirs(self.src_dir, exist_ok=True)
        self.ini_path: str = os.path.join(self.tmp_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f_ini:
            f_ini.write(
                "[paths]\nroot_dir = .\nsources_dir = input_documents\n"
                "transcriptions_dir = extracted_texts\nresults_dir = anonymized_results\n"
                "contacts_file = contacts.txt\nmanual_contacts_file = manual.txt\n"
                "audit_report_file = audits/audit.txt\n"
            )
        with open(os.path.join(self.tmp_dir, "contacts.txt"), "w", encoding="utf-8") as f_c:
            f_c.write("Camille Dupont = Camille D.\n")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_deanon_odt_rtf_and_cli_tools_end_to_end(self) -> None:
        """Vérifie RTF, réversibilité et outils CLI sans dépendance odfpy obligatoire."""
        if importlib.util.find_spec("odf") is not None:
            from odf.opendocument import OpenDocumentText
            from odf.text import P

            odt_p: str = os.path.join(self.src_dir, "compte_rendu.odt")
            odt_doc = OpenDocumentText()
            odt_doc.text.addElement(P(text="Rapport ODT de Camille Dupont."))
            odt_doc.save(odt_p)
        rtf_p: str = os.path.join(self.src_dir, "note_audience.rtf")
        with open(rtf_p, "w", encoding="utf-8") as f_r:
            f_r.write(r"{\rtf1\ansi Note RTF de Camille Dupont.}")
        DocAnonymizerPipelineRunner(PipelineConfig(self.ini_path), prevent_sleep=False).run_all()
        deanon = DocumentDeanonymizer({
            "workspace_root": self.tmp_dir,
            "contacts_file": os.path.join(self.tmp_dir, "contacts.txt"),
            "manual_contacts_file": os.path.join(self.tmp_dir, "manual.txt"),
        })
        props = deanon.analyze_text("Note de Camille D.")
        self.assertTrue(any("Camille Dupont" in str(p) for p in props))
        html_out: str = MarkdownPdfConverter.markdown_to_styled_html("# Guide\n\nTexte de test.\n")
        self.assertIn("<h1>Guide</h1>", html_out)
        res_cli = subprocess.run([sys.executable, os.path.join(ROOT_DIR, "tools", "check_code_rules.py")], cwd=ROOT_DIR, capture_output=True, text=True, check=False)
        self.assertEqual(res_cli.returncode, 0)
