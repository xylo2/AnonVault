# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le suivi d'avancement en direct à l'Étape 6 et la sidebar."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.gui_widgets import set_button_enabled_style
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestStep6LiveTrackingAndSidebar(unittest.TestCase):
    """Vérifie le suivi dynamique de phase, les compteurs et la sidebar."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_step6_ui_")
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
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            self.app = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_sidebar_workspace_label_step7b_and_disabled_button_contrast(self) -> None:
        self.app.gate_new_name_var.set("Dossier_Suivi_Direct")
        self.app._confirm_gate_and_workspace()
        self.app._set_workflow_mode("lawyer", navigate=False)
        self.assertIn("Dossier_Suivi_Direct", self.app.sidebar_ws_var.get())
        self.assertIn("export", self.app.nav_buttons)
        btn_test = tk.Button(self.app, text="Suivant")
        set_button_enabled_style(btn_test, False)
        self.assertEqual(str(btn_test.cget("state")), "disabled")
        self.app._show_page("documents")
        self.assertIn("Étape 1 /", self.app.header_title_var.get())
        self.app._set_workflow_mode("ia", navigate=False)
        self.app._show_page("documents")
        self.assertIn("Étape 1 /", self.app.header_title_var.get())

    def test_live_stats_and_phase_progress_updates(self) -> None:
        self.app.gate_new_name_var.set("Dossier_Progression")
        self.app._confirm_gate_and_workspace()
        self.app._set_workflow_mode("lawyer", navigate=False)
        self.app._show_page("run")
        self.app.is_running = True
        self.app._append_log("[1/2] Extrait : piece_a.txt")
        self.assertIn("Extraction : 50 % (1/2)", self.app.run_progress_label_var.get())
        self.app._on_job_finished(return_code=0, mode="full_with_contacts")
        self.assertFalse(self.app.is_running)
