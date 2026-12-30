# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la détection et du nettoyage des métadonnées cachées."""

import os
import shutil
import sys
import tempfile
import unittest
import docx
from PIL import Image
import pymupdf

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.metadata_cleaner import MetadataCleaner
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class TestMetadataCleaner(unittest.TestCase):
    """Vérifie l'inspection et le nettoyage EXIF/GPS, Word (.docx) et PDF."""

    def setUp(self) -> None:
        """Prépare un répertoire temporaire et un contrôleur."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_meta_clean_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        """Supprime le répertoire temporaire."""
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_inspect_and_clean_image_docx_and_pdf(self) -> None:
        """Vérifie la détection et la suppression des métadonnées sur JPG, PNG, DOCX et PDF."""
        jpg_src: str = os.path.join(self.tmp_root, "photo.jpg")
        img = Image.new("RGB", (32, 32), (100, 140, 200))
        exif = img.getexif()
        exif[271] = "CameraTest"
        exif[34853] = {1: "N", 2: (48.0, 51.0, 0.0)}
        img.save(jpg_src, format="JPEG", exif=exif)

        img_info = MetadataCleaner.inspect_file(jpg_src)
        self.assertTrue(any("EXIF" in f for f in img_info["findings"]))
        self.assertIn("Coordonnées GPS", img_info["findings"])

        jpg_clean: str = os.path.join(self.tmp_root, "photo_clean.jpg")
        self.assertTrue(MetadataCleaner.clean_file(jpg_src, jpg_clean))
        self.assertEqual(MetadataCleaner.inspect_file(jpg_clean)["findings"], [])

        png_src: str = os.path.join(self.tmp_root, "capture.png")
        img.save(png_src, format="PNG", exif=exif)
        self.assertTrue(MetadataCleaner.inspect_file(png_src)["findings"])
        png_clean: str = os.path.join(self.tmp_root, "capture_clean.png")
        self.assertTrue(MetadataCleaner.clean_file(png_src, png_clean))
        self.assertEqual(MetadataCleaner.inspect_file(png_clean)["findings"], [])
        docx_src: str = os.path.join(self.tmp_root, "note.docx")
        doc = docx.Document()
        doc.core_properties.author = "Utilisateur_A"
        doc.core_properties.last_modified_by = "Editeur_Test"
        doc.add_paragraph("Contenu de test.")
        doc.save(docx_src)

        docx_info = MetadataCleaner.inspect_file(docx_src)
        self.assertTrue(any("Auteur" in f for f in docx_info["findings"]))
        docx_clean: str = os.path.join(self.tmp_root, "note_clean.docx")
        self.assertTrue(MetadataCleaner.clean_file(docx_src, docx_clean))
        self.assertEqual(MetadataCleaner.inspect_file(docx_clean)["findings"], [])

        pdf_src: str = os.path.join(self.tmp_root, "piece.pdf")
        pdf_doc = pymupdf.open()
        pdf_doc.new_page().insert_text((72, 72), "Texte PDF")
        pdf_doc.set_metadata({"author": "Utilisateur_A", "title": "Confidentiel"})
        pdf_doc.save(pdf_src)
        pdf_doc.close()

        pdf_info = MetadataCleaner.inspect_file(pdf_src)
        self.assertTrue(any("Auteur" in f for f in pdf_info["findings"]))
        pdf_clean: str = os.path.join(self.tmp_root, "piece_clean.pdf")
        self.assertTrue(MetadataCleaner.clean_file(pdf_src, pdf_clean))
        self.assertEqual(MetadataCleaner.inspect_file(pdf_clean)["findings"], [])

        txt_src: str = os.path.join(self.tmp_root, "brut.txt")
        with open(txt_src, "w", encoding="utf-8") as f_txt:
            f_txt.write("Texte brut")
        self.assertEqual(MetadataCleaner.inspect_file(txt_src)["findings"], [])
        self.assertFalse(
            MetadataCleaner.clean_file(
                txt_src, os.path.join(self.tmp_root, "brut_out.txt")
            )
        )
        self.assertEqual(
            MetadataCleaner.inspect_file(os.path.join(self.tmp_root, "absent.pdf"))[
                "findings"
            ],
            [],
        )

    def test_workspace_scan_and_dossier_exporter_clean_metadata_flag(self) -> None:
        """Vérifie le scan d'espace de travail, les réglages INI et LawyerDossierExporter."""
        ini_p: str = self.ctrl.create_workspace("Dossier_Meta")
        paths = self.ctrl.resolve_workspace_paths(ini_p)
        defaults = WorkspaceSettingsManager.load_settings(ini_p)
        self.assertTrue(defaults["clean_metadata_before_export"])

        pdf_src: str = os.path.join(paths["sources_dir"], "2024-06_facture.pdf")
        pdf_doc = pymupdf.open()
        pdf_doc.new_page().insert_text((72, 72), "Facture")
        pdf_doc.set_metadata({"author": "Auteur_Secret"})
        pdf_doc.save(pdf_src)
        pdf_doc.close()

        scanned = MetadataCleaner.scan_workspace_sources(
            paths["sources_dir"], paths["workspace_root"]
        )
        self.assertEqual(len(scanned), 1)
        nb_tot, nb_cl, _ = MetadataCleaner.clean_workspace_copies(
            paths["sources_dir"],
            os.path.join(self.tmp_root, "copies"),
            paths["workspace_root"],
        )
        self.assertEqual((nb_tot, nb_cl), (1, 1))

        tr_dir: str = os.path.join(paths["transcriptions_dir"], "2024-06", "PDF")
        os.makedirs(tr_dir, exist_ok=True)
        with open(
            os.path.join(tr_dir, "2024-06_facture.txt"), "w", encoding="utf-8"
        ) as f_t:
            f_t.write("Facture")

        exp_clean = LawyerDossierExporter(
            results_dir=paths["results_dir"],
            export_dir=os.path.join(self.tmp_root, "pack_clean"),
            transcriptions_dir=paths["transcriptions_dir"],
            sources_dir=paths["sources_dir"],
            clean_metadata=True,
        )
        exp_clean.export_ai_complete_dossier(
            nominative_report_text="Rapport IA", create_zip=False
        )
        copied_clean: str = os.path.join(
            self.tmp_root,
            "pack_clean",
            "Pieces_Originales",
            "Piece_001_2024-06_2024-06_facture_ORIGINAL.pdf",
        )
        self.assertEqual(MetadataCleaner.inspect_file(copied_clean)["findings"], [])
