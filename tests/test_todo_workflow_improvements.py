# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests des améliorations UX : barre globale, navigation fluide et verrouillage."""

import os
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestTodoWorkflowImprovements(unittest.TestCase):
    """Vérifie la barre globale d'arrière-plan, la navigation fluide et le verrouillage."""

    def setUp(self) -> None:
        """Initialise un dossier de test isolé et récupère l'instance GUI partagée."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_todo_ux_")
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
        self.app.gate_new_name_var.set("Dossier_UX_Test")
        self.app._confirm_gate_and_workspace()

    def tearDown(self) -> None:
        """Stoppe les progressbars, libère l'instance partagée et nettoie le dossier."""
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
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_global_background_bar_and_non_blocking_navigation(self) -> None:
        """Vérifie la barre globale d'arrière-plan et le passage immédiat vers Contacts."""
        started_evt, release_evt = threading.Event(), threading.Event()
        orig_scan = self.app.controller.ws_manager.scan_workspace_step1

        def _controlled_scan(ini: str):
            """Bloque le worker d'arrière-plan jusqu'à vérification de la barre globale."""
            started_evt.set()
            release_evt.wait(timeout=5.0)
            return orig_scan(ini)

        self.app._force_async_bg = True  # type: ignore[attr-defined]
        self.app.controller.ws_manager.scan_workspace_step1 = _controlled_scan  # type: ignore[method-assign]
        self.app._prewarm_cache_result = None
        self.app._step1_scanning_ini = ""
        self.app._trigger_silent_prewarm(force=True)
        self.assertTrue(started_evt.wait(timeout=5.0), "Worker non démarré")
        self.assertIn("step1_scan", self.app._bg_tasks)
        self.assertIn("Étape 1", self.app.global_bg_var.get())
        self.app._show_page("setup")
        self.assertEqual(self.app.active_page_key, "setup")
        release_evt.set()
        deadline: float = time.monotonic() + 5.0
        while time.monotonic() < deadline and "step1_scan" in self.app._bg_tasks:
            self.app.update()
            time.sleep(0.01)
        self.assertNotIn("step1_scan", self.app._bg_tasks)

    def test_running_job_blocks_previous_steps_unless_aborted(self) -> None:
        """Vérifie le blocage des étapes précédentes pendant un traitement en cours."""
        self.app._show_page("run")
        self.app.is_running = True
        fake_proc = MagicMock()
        self.app.current_proc = fake_proc
        with patch(
            "doc_anonymizer.gui_navigation_mixin.messagebox.askyesno",
            return_value=False,
        ) as m_no:
            self.app._show_page("setup")
            m_no.assert_called_once()
            self.assertEqual(self.app.active_page_key, "run")
            self.assertTrue(self.app.is_running)
        with patch(
            "doc_anonymizer.gui_navigation_mixin.messagebox.askyesno", return_value=True
        ) as m_yes:
            self.app._show_page("setup")
            m_yes.assert_called_once()
            self.assertEqual(self.app.active_page_key, "setup")
            self.assertFalse(self.app.is_running)
            fake_proc.terminate.assert_called_once()
            fake_proc.kill.assert_called_once()
