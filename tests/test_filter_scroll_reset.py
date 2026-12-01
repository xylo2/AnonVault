# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Vérifie la remise en haut de liste lors d'un changement de filtre sur les tableaux."""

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


class TestFilterScrollReset(unittest.TestCase):
    """Vérifie que l'ascenseur vertical remonte en haut à chaque changement de filtre."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_scroll_reset_")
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

    def test_changing_filter_resets_vertical_scroll_to_top(self) -> None:
        """Vérifie que yview_moveto(0.0) remonte la liste lors du changement de filtre."""
        self.app.gate_new_name_var.set("Dossier_Scroll_Reset")
        self.app._confirm_gate_and_workspace()
        self.app._show_page("setup")

        self.app.contact_filter_items = [
            {
                "display_name": f"Contact {idx:03d}",
                "alias": f"Contact {idx:03d}",
                "identifiers": [f"user{idx}@exemple.fr"],
                "count": idx % 10,
                "decision": "undecided" if idx % 2 == 0 else "keep",
                "selected": True,
            }
            for idx in range(80)
        ]
        self.app._render_contact_filter_tree(reset_scroll=True)
        self.app.update_idletasks()

        tree = self.app.contacts_filter_tree
        tree.yview_moveto(0.8)
        self.app.update_idletasks()
        top_before, _ = tree.yview()
        self.assertGreater(top_before, 0.1)

        self.app.contact_filter_view_var.set("Gardés")
        self.app._on_contact_view_changed()
        self.app.update_idletasks()
        top_after, _ = tree.yview()
        self.assertEqual(top_after, 0.0)
