# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sans mocks pour couvrir l'intégration DesktopAppKit dans l'UI."""

import tkinter as tk
from tkinter import ttk
import unittest
from desktop_app_kit.tree_columns import TreeviewColumnLayoutManager
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    AccessibleTooltip,
    CleanDropdown,
    CleanSegmentedTabs,
    UI_COLORS,
    UI_FONT_SCALE,
    configure_ttk_styles,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_stat_tile,
    make_styled_button,
    make_widget_keyboard_accessible,
    register_scalable_font,
    scaled_size,
    set_button_enabled_style,
    set_screen_reader_mode,
    set_ui_font_scale,
)


class TestCoverageGuiInternals(unittest.TestCase):
    """Couvre les aides Treeview et widgets réexportés depuis DesktopAppKit."""

    def test_treeview_helpers_and_column_events(self) -> None:
        """Exerce les cases à cocher, glisser clavier et menu de colonnes."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            configure_ttk_styles(root)
            tree = ttk.Treeview(root, columns=("sel", "name", "role"), show="headings")
            tree.heading("sel", text="✓")
            tree.heading("name", text="Nom")
            tree.heading("role", text="Rôle")
            toggled: list[str] = []
            TreeviewTableHelper.bind_trackpad_safe_toggle(tree, toggled.append)
            TreeviewTableHelper.bind_row_context_menu(
                tree, lambda sel: [("Act", lambda: None), None]
            )
            tree.insert("", "end", iid="r1", values=("☑", "Alice", "Avocat"))
            tree.insert("", "end", iid="r2", values=("☐", "Bob", "Client"))

            mgr = TreeviewColumnLayoutManager.attach_to_tree(tree)
            self.assertIsInstance(mgr, TreeviewColumnLayoutManager)
            mgr.move_column_to_x("name", 260)
            mgr.toggle_column_visibility("role")
            mgr.toggle_column_visibility("role")
            mgr.auto_fit_column("name")
            mgr.reset_to_default()
        finally:
            root.destroy()

    def test_widgets_dropdown_tabs_and_scale(self) -> None:
        """Exerce CleanDropdown, CleanSegmentedTabs, Tooltip et set_ui_font_scale."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        old_scale = UI_FONT_SCALE
        try:
            set_screen_reader_mode(True)
            set_screen_reader_mode(False)
            self.assertGreater(scaled_size(12), 0)
            fnt = register_scalable_font(root, "Segoe UI", 10, "bold")
            self.assertIsNotNone(fnt)

            card = make_card(root, title="Titre", subtitle="Sous-titre")
            make_stat_tile(
                card, tk.StringVar(value="42"), "Total", "#2563eb", "#eff6ff"
            )
            btn = make_styled_button(card, "Action", lambda: None, variant="primary")
            set_button_enabled_style(btn, False)
            set_button_enabled_style(btn, True)
            make_widget_keyboard_accessible(btn)

            tip = AccessibleTooltip(btn, "Bulle d'aide")
            tip.show()
            tip.hide()

            var_dd = tk.StringVar(value="Option A")
            dd = make_modern_dropdown(card, var_dd, ["Option A", "Option B"], width=160)
            self.assertIsInstance(dd, CleanDropdown)
            dd._choose("Option B")
            self.assertEqual(var_dd.get(), "Option B")
            dd.configure(values=["Option A", "Option B", "Option C"])

            ent = make_modern_entry(card, tk.StringVar(), placeholder="Saisie...")
            self.assertIsNotNone(ent)

            tab_var = tk.StringVar(value="a")
            tabs = CleanSegmentedTabs(
                card, [("Onglet A", "a"), ("Onglet B", "b")], tab_var
            )
            tabs._select("b")
            self.assertEqual(tab_var.get(), "b")

            set_ui_font_scale(1.1)
            set_ui_font_scale(old_scale)
            self.assertIn("bg", UI_COLORS)
        finally:
            root.destroy()
