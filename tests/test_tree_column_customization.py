# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de personnalisation, persistance et réinitialisation des colonnes."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from desktop_app_kit.tree_columns import TreeviewColumnLayoutManager
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestTreeColumnCustomization(unittest.TestCase):
    """Vérifie le déplacement, masquage, auto-ajustement et persistance des colonnes."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_tree_cols_")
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

    def tearDown(self) -> None:
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_reorder_hide_autofit_persist_and_reset(self) -> None:
        try:
            app1 = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            self.skipTest(f"Environnement headless : {exc}")

        try:
            ini_p: str = app1.controller.create_workspace("Dossier_Test_2026")
            app1._refresh_workspaces(select_ini=ini_p)
            app1._show_page("setup")
            app1.update_idletasks()

            tree1 = app1.contacts_filter_tree
            tree1.insert(
                "",
                "end",
                values=(
                    "? À trier",
                    "Contact_Test_1_Nom_Tres_Long_Pour_Test",
                    "Carnet",
                    "exemple.test",
                    "06 00 00 00 01",
                    "contact1@exemple.test",
                    "0 msg",
                ),
            )
            mgr1 = TreeviewColumnLayoutManager.attach_to_tree(tree1)
            expected_all = [
                "keep",
                "alias",
                "source",
                "domain",
                "phones",
                "emails",
                "count",
            ]
            self.assertEqual(mgr1.get_visible_columns(), expected_all)

            fitted_w: int = mgr1.auto_fit_column("alias")
            self.assertGreater(fitted_w, 150)
            self.assertEqual(int(tree1.column("alias", "width")), fitted_w)

            mgr1.toggle_column_visibility("emails")
            self.assertEqual(
                mgr1.get_visible_columns(),
                ["keep", "alias", "source", "domain", "phones", "count"],
            )

            mgr1.move_column_to_x("phones", 10)
            expected_reordered = [
                "phones",
                "keep",
                "alias",
                "source",
                "domain",
                "count",
            ]
            self.assertEqual(mgr1.get_visible_columns(), expected_reordered)
            self.assertTrue(os.path.isfile(app1._ui_prefs_file))
        finally:
            release_shared_gui_app(app1)

        app2 = acquire_shared_gui_app(self.tmp_root)
        try:
            app2._refresh_workspaces(select_ini=ini_p)
            app2._show_page("setup")
            app2.update_idletasks()
            tree2 = app2.contacts_filter_tree
            mgr2 = TreeviewColumnLayoutManager.attach_to_tree(tree2)
            self.assertEqual(mgr2.get_visible_columns(), expected_reordered)
            self.assertEqual(int(tree2.column("alias", "width")), fitted_w)

            mgr2.reset_to_default()
            self.assertEqual(mgr2.get_visible_columns(), expected_all)
            self.assertEqual(int(tree2.column("alias", "width")), 150)
        finally:
            release_shared_gui_app(app2)
