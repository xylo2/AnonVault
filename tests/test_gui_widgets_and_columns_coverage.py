# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des widgets, zoom, colonnes Treeview et gestion d'alimentation."""

import os
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import patch
from desktop_app_kit.tree_columns import TreeviewColumnLayoutManager
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.power_manager import SystemSleepInhibitor


class TestGuiWidgetsAndColumnsCoverage(unittest.TestCase):
    """Couvre gui_widgets, tree_columns et SystemSleepInhibitor."""

    def test_font_scale_persistence_and_widgets(self) -> None:
        """Vérifie le zoom global, la sauvegarde JSON et les widgets stylisés."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        orig_scale = _gw.UI_FONT_SCALE
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                prefs_p = os.path.join(tmpdir, "prefs.json")
                _gw.configure_ttk_styles(root)
                new_s = _gw.set_ui_font_scale(1.2, prefs_path=prefs_p)
                self.assertEqual(new_s, 1.2)
                _gw.UI_FONT_SCALE = 1.0
                loaded = _gw.load_saved_ui_font_scale(prefs_p)
                self.assertEqual(loaded, 1.2)

                var_tab = tk.StringVar(value="a")
                tabs = _gw.CleanSegmentedTabs(
                    root, [("Onglet A", "a"), ("Onglet B", "b")], var_tab
                )
                tabs.set_option_labels({"a": "Onglet A (3)"})
                tabs._select("b")
                self.assertEqual(var_tab.get(), "b")

                btn = _gw.make_styled_button(
                    root,
                    text="Action",
                    command=lambda: None,
                    variant="primary",
                    tooltip="Aide bouton",
                )
                _gw.set_button_enabled_style(btn, False)
                _gw.set_button_enabled_style(btn, True)
                tile_var = tk.StringVar(value="42")
                _gw.make_stat_tile(root, tile_var, "Documents", "#1d4ed8", "#eff6ff")
        finally:
            _gw.set_ui_font_scale(orig_scale)
            root.destroy()

    def test_treeview_column_layout_manager(self) -> None:
        """Vérifie le réordonnancement, masquage, auto-fit et persistance de colonnes."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                prefs_p = os.path.join(tmpdir, "ui_prefs.json")
                tree = ttk.Treeview(
                    root, columns=("col_a", "col_b", "col_c"), show="headings"
                )
                for cid in ("col_a", "col_b", "col_c"):
                    tree.heading(cid, text=cid.upper())
                    tree.column(cid, width=100)
                tree.insert(
                    "",
                    "end",
                    values=("Valeur courte", "Texte beaucoup plus long", "12"),
                )

                mgr = TreeviewColumnLayoutManager(tree, "test_tbl", prefs_p)
                fitted = mgr.auto_fit_column("col_b")
                self.assertGreaterEqual(fitted, 55)
                mgr.move_column_to_x("col_c", 10)
                self.assertEqual(mgr.get_visible_columns()[0], "col_c")
                mgr.toggle_column_visibility("col_b")
                self.assertNotIn("col_b", mgr.get_visible_columns())
                mgr.toggle_column_visibility("col_b")
                self.assertIn("col_b", mgr.get_visible_columns())

                mgr2 = TreeviewColumnLayoutManager(tree, "test_tbl", prefs_p)
                mgr2.apply_saved_layout()
                mgr2.reset_to_default()
                self.assertEqual(
                    mgr2.get_visible_columns(), ["col_a", "col_b", "col_c"]
                )
        finally:
            root.destroy()

    def test_sleep_inhibitor_disabled_and_mocked(self) -> None:
        """Vérifie le gestionnaire de contexte SystemSleepInhibitor."""
        with SystemSleepInhibitor(enabled=False) as inh:
            self.assertFalse(inh.enabled)
        with patch("os.name", "posix"), patch("sys.platform", "linux"):
            with patch("shutil.which", return_value=None) as mock_which:
                with SystemSleepInhibitor(enabled=True) as inh_lin:
                    self.assertIsNone(inh_lin._linux_proc)
                self.assertEqual(mock_which.call_count, 1)


if __name__ == "__main__":
    unittest.main()
