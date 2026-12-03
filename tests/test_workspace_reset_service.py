# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour la réinitialisation du traitement d'un dossier."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.workspace_reset_service import WorkspaceResetService


class TestWorkspaceResetService(unittest.TestCase):
    """Vérifie que le reset purge les sorties/caches tout en préservant les réglages."""

    def test_reset_preserves_config_and_contacts_while_clearing_outputs(self) -> None:
        """Le reset supprime transcriptions/lots/caches mais garde config et contacts."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ctrl = AnonymizerGuiController(tmp_dir)
            ini_path = ctrl.create_workspace("Affaire_Reset")
            paths = ctrl.resolve_workspace_paths(ini_path)
            ws_root = paths["workspace_root"]

            manual_f = paths["manual_contacts_file"]
            with open(manual_f, "w", encoding="utf-8") as f_man:
                f_man.write("Utilisateur_A = Utilisateur A.\n")
            dec_f = os.path.join(paths["contacts_dir"], "contacts_decisions.json")
            with open(dec_f, "w", encoding="utf-8") as f_dec:
                json.dump({"utilisateur_a": "keep"}, f_dec)
            src_f = os.path.join(paths["sources_dir"], "piece_test.txt")
            with open(src_f, "w", encoding="utf-8") as f_src:
                f_src.write("Contenu source\n")
            ign_dup = os.path.join(ws_root, "audits", "ignored_duplicates.json")
            with open(ign_dup, "w", encoding="utf-8") as f_ign:
                json.dump({"ignored_paths": []}, f_ign)

            trans_f = os.path.join(paths["transcriptions_dir"], "2026-01", "PDF", "a.txt")
            os.makedirs(os.path.dirname(trans_f), exist_ok=True)
            with open(trans_f, "w", encoding="utf-8") as f_tr:
                f_tr.write("Extrait\n")
            batch_f = os.path.join(paths["results_dir"], "batch_01", "anonymized_part_001.txt")
            os.makedirs(os.path.dirname(batch_f), exist_ok=True)
            with open(batch_f, "w", encoding="utf-8") as f_bt:
                f_bt.write("Lot\n")
            cache_dir = os.path.join(ws_root, "audits", ".comm_extraction_cache")
            os.makedirs(cache_dir, exist_ok=True)
            with open(os.path.join(cache_dir, "idx.json"), "w", encoding="utf-8") as f_ca:
                f_ca.write("{}")
            os.makedirs(os.path.join(ws_root, "pack_avocat"), exist_ok=True)

            removed = ctrl.reset_workspace_processing(ini_path)
            self.assertGreaterEqual(removed, 4)
            self.assertTrue(os.path.isfile(ini_path))
            self.assertTrue(os.path.isfile(manual_f))
            self.assertTrue(os.path.isfile(dec_f))
            self.assertTrue(os.path.isfile(src_f))
            self.assertTrue(os.path.isfile(ign_dup))
            self.assertEqual(os.listdir(paths["transcriptions_dir"]), [])
            self.assertEqual(os.listdir(paths["results_dir"]), [])
            self.assertFalse(os.path.exists(cache_dir))
            self.assertFalse(os.path.exists(os.path.join(ws_root, "pack_avocat")))
    def test_reset_on_missing_workspace_returns_zero(self) -> None:
        """Retourne 0 si le chemin du dossier n'existe pas."""
        self.assertEqual(
            WorkspaceResetService.reset_processing_outputs({"workspace_root": ""}),
            0,
        )

    def test_gui_confirm_and_reset_processing_button(self) -> None:
        """Le bouton GUI demande confirmation et remet à zéro l'avancement."""
        from gui_anonymizer import AnonymizerGuiApp

        app = AnonymizerGuiApp(skip_startup_gate=True)
        try:
            with tempfile.TemporaryDirectory() as tmp_dir:
                ctrl = AnonymizerGuiController(tmp_dir)
                ini_path = ctrl.create_workspace("Test_UI_Reset")
                app.controller = ctrl
                app.current_ini_var.set(ini_path)
                app.run_progress_label_var.set("100 % — Traitement terminé.")
                with patch("tkinter.messagebox.askyesno", return_value=True):
                    app._confirm_and_reset_processing()
                self.assertIn("réinitialisé", app.run_progress_label_var.get().lower())
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
