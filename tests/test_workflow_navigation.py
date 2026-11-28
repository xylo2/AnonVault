# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer


class TestWorkflowNavigation(unittest.TestCase):
    """Vérifie la navigation des étapes dans l'interface graphique."""

    def setUp(self) -> None:
        """Prépare un répertoire de travail isolé et une fenêtre masquée."""
        os.environ["ANONYMIZER_SCREEN_READER"] = "1"
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_wf_nav_")
        os.makedirs(os.path.join(self.tmp_dir, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_dir, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        with open(
            os.path.join(self.tmp_dir, "data", "prenoms.txt"),
            "w",
            encoding="utf-8",
        ) as f_p:
            f_p.write("camille\nmarc\n")

        self._orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_dir
        try:
            self.app = gui_anonymizer.AnonymizerGuiApp()
            self.app.withdraw()
            self.app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_dir, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")
    def tearDown(self) -> None:
        """Détruit proprement la fenêtre et restaure ROOT_DIR."""
        if hasattr(self, "app") and self.app is not None:
            try:
                self.app.destroy()
            except tk.TclError:
                pass
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_workflow_step_navigation_and_workspace_creation(self) -> None:
        """Vérifie la création d'un dossier et la navigation entre étapes."""
        self.app.gate_new_name_var.set("Affaire_Nav")
        self.app._confirm_gate_and_workspace()
        self.assertEqual(self.app.active_page_key, "documents")
        self.assertTrue(os.path.isfile(self.app.current_ini_var.get()))

        for page_key in ("setup", "sms", "chats", "mode", "run", "export"):
            self.app._show_page(page_key)
            self.app.update_idletasks()
            self.assertEqual(self.app.active_page_key, page_key)


if __name__ == "__main__":
    unittest.main()
