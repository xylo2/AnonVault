# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests des améliorations UX : barre globale, navigation fluide et verrouillage en cours."""
import os
import shutil
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer


class TestTodoWorkflowImprovements(unittest.TestCase):
    """Vérifie la barre globale d'arrière-plan, la navigation fluide et le verrouillage."""

    def setUp(self) -> None:
        """Initialise un dossier de test isolé et une instance GUI."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_todo_ux_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_root
        try:
            self.app = gui_anonymizer.AnonymizerGuiApp()
            self.app.withdraw()
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")
        self.app.gate_new_name_var.set("Dossier_UX_Test")
        self.app._confirm_gate_and_workspace()
        self.app.update()

    def tearDown(self) -> None:
        """Stoppe toutes les progressbars, détruit la fenêtre et nettoie le dossier."""
        self.app._closing = True
        stack = [self.app]
        while stack:
            w = stack.pop()
            if isinstance(w, ttk.Progressbar):
                try:
                    w.stop()
                    w.configure(mode="determinate")
                except Exception:
                    pass
            try:
                stack.extend(w.winfo_children())
            except Exception:
                pass
        try:
            self.app.update_idletasks()
            self.app.destroy()
        except Exception:
            pass
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_global_background_bar_and_non_blocking_navigation(self) -> None:
        """Vérifie la barre globale d'arrière-plan et le passage immédiat vers Contacts."""
        started_evt, release_evt = threading.Event(), threading.Event()
        orig_scan = self.app.controller.ws_manager.scan_workspace_step1

        def _controlled_scan(ini: str):
            """Bloque le worker d'arrière-plan jusqu'à vérification de la barre globale."""
            started_evt.set()
            release_evt.wait(timeout=2.0)
            return orig_scan(ini)

        self.app._force_async_bg = True  # type: ignore[attr-defined]
        self.app._prewarm_cache_result = None
        self.app._step1_scanning_ini = ""
        self.app.controller.ws_manager.scan_workspace_step1 = _controlled_scan  # type: ignore[method-assign]
        self.app._show_page("documents")
        self.app._trigger_silent_prewarm(force=True)
        self.assertTrue(started_evt.wait(timeout=2.0), f"ini={self.app.current_ini_var.get()!r}")
        self.app.update()
        self.assertIn("step1_scan", self.app._bg_tasks)
        self.assertIn("Étape 1", self.app._bg_tasks["step1_scan"])
        self.app._show_page("setup")
        self.app.update()
        self.assertEqual(self.app.active_page_key, "setup")
        release_evt.set()
        for _ in range(50):
            while self.app.tk.dooneevent(2):
                pass
            if "step1_scan" not in self.app._bg_tasks:
                break
            threading.Event().wait(0.02)
        self.assertNotIn("step1_scan", self.app._bg_tasks)

    def test_running_job_blocks_previous_steps_unless_aborted(self) -> None:
        """Vérifie le blocage des étapes précédentes pendant un traitement en cours."""
        self.app._show_page("run")
        self.app.is_running = True
        fake_proc = MagicMock()
        self.app.current_proc = fake_proc
        with patch("doc_anonymizer.gui_navigation_mixin.messagebox.askyesno", return_value=False):
            self.app._show_page("setup")
            self.assertEqual(self.app.active_page_key, "run")
            self.assertTrue(self.app.is_running)
        with patch("doc_anonymizer.gui_navigation_mixin.messagebox.askyesno", return_value=True):
            self.app._show_page("setup")
            self.assertEqual(self.app.active_page_key, "setup")
            self.assertFalse(self.app.is_running)
            fake_proc.terminate.assert_called()
            fake_proc.kill.assert_called()
