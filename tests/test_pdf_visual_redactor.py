# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires du caviardage PDF visuel irréversible via PyMuPDF."""

import os
import shutil
import sys
import tempfile
import unittest
import pymupdf

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pdf_visual_redactor import PdfVisualRedactor
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class TestPdfVisualRedactor(unittest.TestCase):
    """Vérifie le caviardage irréversible des PDF, les collisions et le pipeline."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_pdf_redact_")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    @staticmethod
    def _create_sample_pdf(pdf_path: str, pages_lines: list[list[str]]) -> None:
        """Crée un fichier PDF multi-pages avec les lignes fournies."""
        os.makedirs(os.path.dirname(os.path.abspath(pdf_path)), exist_ok=True)
        doc = pymupdf.open()
        for lines in pages_lines:
            page = doc.new_page()
            y_pos: float = 72.0
            for line in lines:
                page.insert_text((72, y_pos), line)
                y_pos += 24.0
        doc.save(pdf_path)
        doc.close()

    @staticmethod
    def _read_pdf_text(pdf_path: str) -> str:
        """Extrait le texte intégral d'un fichier PDF."""
        doc = pymupdf.open(pdf_path)
        try:
            return "\n".join(p.get_text("text") for p in doc)
        finally:
            doc.close()

    def test_irreversible_multipage_redaction_and_filename_collision(self) -> None:
        """Purge le texte sous-jacent multi-pages et évite l'écrasement homonyme."""
        ini_path: str = self.ctrl.create_workspace("Dossier_Caviardage_PDF")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
            f_c.write("Camille Dupont = Camille D.\n")
        with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
            f_m.write("Marc Lefevre = Marc L.\n")

        pdf_a: str = os.path.join(paths["sources_dir"], "lot_a", "facture.pdf")
        pdf_b: str = os.path.join(paths["sources_dir"], "lot_b", "facture.pdf")
        self._create_sample_pdf(
            pdf_a,
            [
                ["Page 1 : Camille Dupont — test1@exemple.invalid"],
                ["Page 2 : 06 00 00 00 01 — NIR 1 85 05 75 123 456 42"],
            ],
        )
        self._create_sample_pdf(pdf_b, [["Doublon nom : Marc Lefevre à Versailles."]])

        nb_pdfs, nb_zones, out_dir = self.ctrl.redact_workspace_pdfs(ini_path)
        self.assertEqual(nb_pdfs, 2)
        self.assertGreaterEqual(nb_zones, 6)

        out_a: str = os.path.join(out_dir, "caviarde_facture.pdf")
        out_b: str = os.path.join(out_dir, "caviarde_facture_2.pdf")
        self.assertTrue(os.path.isfile(out_a))
        self.assertTrue(os.path.isfile(out_b))

        txt_a: str = self._read_pdf_text(out_a)
        for forbidden in (
            "Camille Dupont",
            "test1@exemple.invalid",
            "06 00 00 00 01",
            "1850575123456",
        ):
            self.assertNotIn(forbidden, txt_a)
        self.assertIn("Page 1", txt_a)
        self.assertIn("Page 2", txt_a)

        txt_b: str = self._read_pdf_text(out_b)
        self.assertNotIn("Marc Lefevre", txt_b)
        self.assertNotIn("Versailles", txt_b)
        self.assertIn("Doublon nom", txt_b)

    def test_pipeline_automatic_redaction_and_workspace_settings(self) -> None:
        """Vérifie l'option visual_pdf_redaction dans WorkspaceSettings et le pipeline."""
        ini_path: str = self.ctrl.create_workspace("Dossier_Pipeline_PDF")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        defaults = WorkspaceSettingsManager.load_settings(ini_path)
        self.assertFalse(defaults["visual_pdf_redaction"])

        WorkspaceSettingsManager.save_settings(
            ini_path,
            {
                **defaults,
                "visual_pdf_redaction": True,
                "enable_ocr": False,
                "enable_audio": False,
            },
        )
        self.assertTrue(
            WorkspaceSettingsManager.load_settings(ini_path)["visual_pdf_redaction"]
        )

        ext_dir: str = os.path.join(self.tmp_root, "pieces_liees")
        os.makedirs(ext_dir, exist_ok=True)
        linked_pdf: str = os.path.join(ext_dir, "facture_client.pdf")
        self._create_sample_pdf(
            linked_pdf, [["Facture envoyée à sophie.martin@exemple.invalid."]]
        )
        self.ctrl.register_or_copy_sources(
            ini_path, [linked_pdf], copy_external=False
        )

        cfg = PipelineConfig(ini_path)
        DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()

        redacted_linked: str = os.path.join(
            paths["results_dir"], "pdf_caviardes", "caviarde_facture_client.pdf"
        )
        self.assertTrue(os.path.isfile(redacted_linked))
        self.assertNotIn(
            "sophie.martin@exemple.invalid", self._read_pdf_text(redacted_linked)
        )

        empty_ini: str = self.ctrl.create_workspace("Dossier_Sans_PDF")
        self.assertEqual(
            PdfVisualRedactor(PipelineConfig(empty_ini)).redact_all_pdfs()[:2], (0, 0)
        )
