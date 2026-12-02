# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de l'écran final « Constituer un dossier complet depuis le compte-rendu IA »."""

import json
import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import zipfile
import docx

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer


class TestDossierBuilderPage(unittest.TestCase):
    """Vérifie l'analyse du retour IA, le tableau de contrôle et la génération du dossier."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_dossier_builder_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        with open(os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8") as f_p:
            f_p.write("camille\nmarc\n")
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_root
        try:
            self.app = gui_anonymizer.AnonymizerGuiApp()
            self.app.withdraw()
            self.app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        if hasattr(self, "app") and self.app is not None:
            try:
                self.app.destroy()
            except tk.TclError:
                pass
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_analyze_select_pieces_and_export_complete_dossier_zip(self) -> None:
        """Vérifie import .docx, filtrage des pièces, garde-fous et export avec/sans ZIP."""
        self.app.gate_new_name_var.set("Dossier_Builder_IA")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
            json.dump({"Camille Dupont": {"alias": "Camille D.", "real_name": "Camille Dupont"}}, f_m)

        orig_pdf: str = os.path.join(paths["sources_dir"], "2024-05-12_certificat_Camille_Dupont.pdf")
        with open(orig_pdf, "wb") as f_pdf:
            f_pdf.write(b"%PDF-1.4 FAKE")

        ext_1: str = os.path.join(paths["transcriptions_dir"], "2024-05", "PDF", "2024-05-12_certificat_Camille_Dupont.txt")
        ext_2: str = os.path.join(paths["transcriptions_dir"], "2024-06", "Documents", "2024-06-01_note_ecartee.txt")
        os.makedirs(os.path.dirname(ext_1), exist_ok=True)
        os.makedirs(os.path.dirname(ext_2), exist_ok=True)
        with open(ext_1, "w", encoding="utf-8") as f_e1:
            f_e1.write("Certificat médical nominatif de Camille Dupont.\n")
        with open(ext_2, "w", encoding="utf-8") as f_e2:
            f_e2.write("Note annexe à décocher.\n")

        src_map: str = os.path.join(os.path.dirname(paths["audit_report_file"]), "source_files_mapping.json")
        with open(src_map, "w", encoding="utf-8") as f_sm:
            json.dump({
                "files": {
                    "extracted_texts/2024-05/PDF/2024-05-12_certificat_Camille_D..txt": {
                        "extracted_file": ext_1,
                        "original_source_file": orig_pdf,
                    },
                    "extracted_texts/2024-06/Documents/2024-06-01_note_ecartee.txt": {
                        "extracted_file": ext_2,
                        "original_source_file": "",
                    },
                }
            }, f_sm)

        self.app._show_page("dossier_builder")
        with patch("doc_anonymizer.gui_dossier_builder_page.messagebox.showwarning") as mock_warn:
            self.app._export_complete_dossier_ui()
            mock_warn.assert_called_once()

        ai_docx: str = os.path.join(self.tmp_root, "retour_ia.docx")
        doc_in = docx.Document()
        doc_in.add_paragraph("Synthèse pour Camille D. :")
        doc_in.add_paragraph("- Pièce 1 : extracted_texts/2024-05/PDF/2024-05-12_certificat_Camille_D..txt")
        doc_in.add_paragraph("- Pièce 2 : extracted_texts/2024-06/Documents/2024-06-01_note_ecartee.txt")
        doc_in.save(ai_docx)

        with patch("doc_anonymizer.gui_dossier_builder_page.filedialog.askopenfilename", return_value=ai_docx):
            self.app._import_ai_report_for_dossier()
        self.assertEqual(len(self.app.dossier_cited_items), 2)

        self.app.dossier_pieces_tree.selection_set(["0", "1"])
        self.app._toggle_selected_dossier_pieces()
        with patch("doc_anonymizer.gui_dossier_builder_page.messagebox.showwarning") as mock_warn_none:
            self.app._export_complete_dossier_ui()
            mock_warn_none.assert_called_once()

        self.app._toggle_dossier_piece_by_id("0")
        self.app.dossier_create_zip_var.set(False)
        with patch("doc_anonymizer.gui_dossier_builder_page.messagebox.showinfo"), patch.object(
            self.app, "_open_path_in_os"
        ):
            self.app._export_complete_dossier_ui()

        out_dir: str = os.path.join(paths["workspace_root"], "dossier_complet_ia")
        self.assertFalse(os.path.exists(os.path.join(out_dir, "Dossier_Complet_Nominatif.zip")))

        self.app.dossier_create_zip_var.set(True)
        with patch("doc_anonymizer.gui_dossier_builder_page.messagebox.showinfo"), patch.object(
            self.app, "_open_path_in_os"
        ):
            self.app._export_complete_dossier_ui()

        with open(os.path.join(out_dir, "00_Compte_Rendu_IA_Nominatif.md"), "r", encoding="utf-8") as f_md:
            self.assertIn("Camille Dupont", f_md.read())
        with zipfile.ZipFile(os.path.join(out_dir, "Dossier_Complet_Nominatif.zip"), "r") as zf:
            names = zf.namelist()
            self.assertIn("00_Compte_Rendu_IA_Nominatif.docx", names)
            self.assertIn("01_Bordereau_des_Pieces.csv", names)
            self.assertIn("02_Recueil_Chronologique.docx", names)
            self.assertTrue(any(n.startswith("Pieces_Originales/") and n.endswith("_ORIGINAL.pdf") for n in names))
            self.assertFalse(any("note_ecartee" in n for n in names))


if __name__ == "__main__":
    unittest.main()
