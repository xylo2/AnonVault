# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la barre latérale et du suivi de l'étape 6."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_widgets import set_button_enabled_style
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
import gui_anonymizer


class TestStep6LiveTrackingAndSidebar(unittest.TestCase):
    """Vérifie le suivi en direct de l'Étape 6, la barre latérale et le compteur d'étapes."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_step6_live_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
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
    def test_sidebar_workspace_label_step7b_and_disabled_button_contrast(self) -> None:
        self.assertEqual(self.app.sidebar_ws_var.get(), "Aucun dossier actif")
        self.app.gate_new_name_var.set("Dossier_Suivi_Direct")
        self.app._confirm_gate_and_workspace()
        self.assertEqual(self.app.sidebar_ws_var.get(), "Dossier : Dossier_Suivi_Direct")

        btn_7b = self.app.nav_buttons["contacts_export"]
        self.assertEqual(btn_7b.cget("text").strip(), "7b. Export carnet")

        btn_test = tk.Button(self.app, text="Action")
        set_button_enabled_style(btn_test, False, active_variant="primary")
        self.assertEqual(btn_test.cget("fg"), "#334155")
        self.assertEqual(btn_test.cget("disabledforeground"), "#334155")
        btn_test.destroy()

        self.app._refresh_workspaces(select_ini=os.path.join(self.tmp_root, "inexistant.ini"))
        self.assertEqual(self.app.sidebar_ws_var.get(), "Aucun dossier actif")

    def test_header_step_counter_synchronized_across_modes_and_duplicates(self) -> None:
        self.app.gate_new_name_var.set("Dossier_Compteur_Etapes")
        self.app._confirm_gate_and_workspace()

        self.app._set_workflow_mode("ia", navigate=False)
        self.app._show_page("documents")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 1 / 11 —"))
        self.app._show_page("contacts_export")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 8 / 11 —"))
        self.app._show_page("deanon")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 10 / 11 —"))
        self.app._show_page("dossier_builder")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 11 / 11 —"))

        self.app.duplicate_filter_items = [{"group_id": "G1", "path": "a.txt", "selected": True}]
        self.app._sync_header_and_sidebar("dossier_builder")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 12 / 12 —"))
        self.app.duplicate_filter_items = []

        self.app._set_workflow_mode("lawyer", navigate=False)
        self.app._show_page("documents")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 1 / 7 —"))
        self.app._show_page("export")
        self.assertTrue(self.app.header_title_var.get().startswith("Étape 7 / 7 —"))
    def test_live_stats_and_phase_progress_updates(self) -> None:
        self.app.gate_new_name_var.set("Dossier_Progression")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        self.app._show_page("run")
        with patch.object(self.app.controller, "count_discovered_contacts", return_value=3):
            self.app.is_running = True
            self.app._set_buttons_state(False)
            self.app._refresh_dashboard_cards()
            self.assertEqual(str(self.app.btn_after_run_next.cget("state")), "disabled")
            self.assertFalse(bool(self.app.btn_review_discovered.winfo_manager()))
            self.app._go_to_step_after_run()
            self.app._open_discovered_contacts_review()
            self.assertEqual(self.app.active_page_key, "run")

            self.app._append_log("[1/2] Extrait : piece_a.txt")
            self.assertIn("Extraction : 50 % (1/2)", self.app.run_progress_label_var.get())
            self.app._append_log('[STATS_LIVE] {"docs": 2, "names": 5, "coords": 3, "ids": 1, "locs": 4}')
            self.assertEqual((self.app.stat_vars["docs"].get(), self.app.stat_vars["names"].get()), ("2", "5"))
            self.app._append_log("    [Anonymisation 2/2] piece_b.txt")
            self.assertIn("Anonymisation : 100 % (2/2)", self.app.run_progress_label_var.get())
            self.app._append_log("=== SECONDE PASSE D'ANONYMISATION ===")
            self.assertIn("Seconde passe", self.app.run_progress_label_var.get())

            self.app._on_job_finished(return_code=0, mode="full_with_contacts")
            self.assertFalse(self.app.is_running)
            self.assertEqual(str(self.app.btn_after_run_next.cget("state")), "normal")
            self.assertTrue(bool(self.app.btn_review_discovered.winfo_manager()))
            self.assertIn("3", str(self.app.btn_review_discovered.cget("text")))

        with open(os.path.join(paths["sources_dir"], "note.txt"), "w", encoding="utf-8") as f_s:
            f_s.write("Document de test pour émission [STATS_LIVE].\n")
        DocAnonymizerPipelineRunner(PipelineConfig(ini_p), prevent_sleep=False).run_all()
        self.app._refresh_dashboard_cards()
        self.assertEqual(self.app.stat_vars["docs"].get(), "1")


if __name__ == "__main__":
    unittest.main()
