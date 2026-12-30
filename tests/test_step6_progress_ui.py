# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la barre de progression et des états à l'Étape 6."""

import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestStep6ProgressUi(unittest.TestCase):
    """Vérifie le démarrage continu (1 % -> 8 %), l'absence de redondance et le contraste."""

    def test_startup_progress_and_no_redundant_status_on_run_page(self) -> None:
        """Vérifie la barre déterministe au démarrage et l'absence de triple redondance."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            try:
                app = acquire_shared_gui_app(tmp_dir)
            except tk.TclError as exc:
                self.skipTest(f"Affichage Tkinter indisponible : {exc}")
                return
            try:
                ini_p = app.controller.create_workspace("Affaire_Prog_Test")
                app._refresh_workspaces(select_ini=ini_p)
                with patch("threading.Thread"):
                    app._start_job("anonymize_only")
                self.assertEqual(str(app.progress.cget("mode")), "determinate")
                self.assertGreaterEqual(float(app.progress.cget("value")), 1.0)
                self.assertIn("1 %", app.run_progress_label_var.get())
                self.assertEqual(app.global_bg_var.get(), "")
                self.assertNotIn("Traitement en cours", app.status_var.get())
                self.assertEqual(str(app.btn_main_run.cget("state")), "disabled")
                self.assertEqual(
                    str(app.btn_main_run.cget("disabledforeground")), "#334155"
                )
                app._tick_startup_progress()
                self.assertIn("2 %", app.run_progress_label_var.get())
                app._append_log("[2/4] Extrait : piece_test.pdf")
                self.assertIn("50 %", app.run_progress_label_var.get())
                self.assertEqual(float(app.progress.cget("value")), 50.0)
            finally:
                release_shared_gui_app(app)


if __name__ == "__main__":
    unittest.main()
