# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires du caviardage PDF visuel irréversible via PyMuPDF."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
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
    """Vérifie le caviardage irréversible des PDF et son intégration au pipeline."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_pdf_redact_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        with open(os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8") as f_p:
            f_p.write("camille\nmarc\nsophie\n")
        with open(os.path.join(self.tmp_root, "data", "villes_masquees.txt"), "w", encoding="utf-8") as f_v:
            f_v.write("Ville-Alpha\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    @staticmethod
    def _create_sample_pdf(pdf_path: str, lines: list[str]) -> None:
        """Crée un fichier PDF contenant les lignes de texte fournies."""
        os.makedirs(os.path.dirname(os.path.abspath(pdf_path)), exist_ok=True)
        doc = pymupdf.open()
        page = doc.new_page()
        y_pos: float = 72.0
        for line in lines:
            page.insert_text((72, y_pos), line)
            y_pos += 24.0
        doc.save(pdf_path)
        doc.close()

    def test_irreversible_pdf_redaction_purges_underlying_text(self) -> None:
        """Vérifie que PyMuPDF supprime définitivement le texte sous-jacent des PDF."""
        ini_path: str = self.ctrl.create_workspace("Dossier_Caviardage_PDF")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
            f_c.write("Camille Dupont = Camille D.\n")
        with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
            f_m.write("Marc Lefevre = Marc L.\n")

        src_pdf: str = os.path.join(paths["sources_dir"], "attestation_medicale.pdf")
        self._create_sample_pdf(
            src_pdf,
            [
                "Attestation pour Camille Dupont et Marc Lefevre.",
                "Contact : test1@exemple.invalid — 06 00 00 00 01.",
                "Commune : Ville-Alpha — NIR : 1 85 05 75 123 456 42.",
                "Mentions neutres à conserver intactes.",
            ],
        )

        nb_pdfs, nb_zones, out_dir = self.ctrl.redact_workspace_pdfs(ini_path)
        self.assertEqual(nb_pdfs, 1)
        self.assertGreaterEqual(nb_zones, 5)

        redacted_pdf: str = os.path.join(out_dir, "caviarde_attestation_medicale.pdf")
        self.assertTrue(os.path.isfile(redacted_pdf))
        doc_out = pymupdf.open(redacted_pdf)
        extracted_after: str = "\n".join(p.get_text("text") for p in doc_out)
        doc_out.close()

        for forbidden in (
            "Camille Dupont",
            "Marc Lefevre",
            "test1@exemple.invalid",
            "06 00 00 00 01",
            "Ville-Alpha",
            "1850575123456",
        ):
            self.assertNotIn(forbidden, extracted_after)
        self.assertIn("Mentions neutres", extracted_after)

        with open(src_pdf, "rb") as f_orig:
            self.assertGreater(len(f_orig.read()), 0)

    def test_pipeline_automatic_redaction_and_workspace_settings(self) -> None:
        """Vérifie l'option visual_pdf_redaction dans WorkspaceSettings et le pipeline."""
        ini_path: str = self.ctrl.create_workspace("Dossier_Pipeline_PDF")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        defaults = WorkspaceSettingsManager.load_settings(ini_path)
        self.assertFalse(defaults["visual_pdf_redaction"])

        WorkspaceSettingsManager.save_settings(
            ini_path, {**defaults, "visual_pdf_redaction": True, "enable_ocr": False, "enable_audio": False}
        )
        self.assertTrue(WorkspaceSettingsManager.load_settings(ini_path)["visual_pdf_redaction"])

        ext_dir: str = os.path.join(self.tmp_root, "pieces_liees")
        os.makedirs(ext_dir, exist_ok=True)
        linked_pdf: str = os.path.join(ext_dir, "facture_client.pdf")
        self._create_sample_pdf(linked_pdf, ["Facture envoyée à sophie.martin@exemple.invalid."])
        self.ctrl.register_or_copy_sources(ini_path, [linked_pdf], copy_external=False)

        cfg = PipelineConfig(ini_path)
        self.assertTrue(cfg.visual_pdf_redaction)
        DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()

        redacted_linked: str = os.path.join(
            paths["results_dir"], "pdf_caviardes", "caviarde_facture_client.pdf"
        )
        self.assertTrue(os.path.isfile(redacted_linked))
        doc_out = pymupdf.open(redacted_linked)
        txt_out: str = "\n".join(p.get_text("text") for p in doc_out)
        doc_out.close()
        self.assertNotIn("sophie.martin@exemple.invalid", txt_out)

        empty_ini: str = self.ctrl.create_workspace("Dossier_Sans_PDF")
        self.assertEqual(PdfVisualRedactor(PipelineConfig(empty_ini)).redact_all_pdfs()[:2], (0, 0))
