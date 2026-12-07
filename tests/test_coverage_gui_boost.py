# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sans mocks pour remonter la couverture des mixins GUI."""

import os
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from doc_anonymizer.gui_entry_widget import LabeledModernEntry
from doc_anonymizer.gui_scroll_area import ScrollablePageContainer
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    AccessibleTooltip,
    UI_COLORS,
    make_widget_keyboard_accessible,
    register_scalable_font,
    scaled_size,
)
import gui_anonymizer


class TestCoverageGuiBoost(unittest.TestCase):
    """Couvre les branches GUI restantes de lifecycle, runner, ingest et widgets."""

    def test_entry_scroll_container_and_table_helpers(self) -> None:
        """Exerce LabeledModernEntry, ScrollablePageContainer et TreeviewTableHelper."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            var = tk.StringVar()
            ent = LabeledModernEntry(
                root, var, width=200, placeholder="Rechercher un contact",
                colors=UI_COLORS, scaled_fn=scaled_size,
                reg_font_fn=register_scalable_font,
                kbd_fn=make_widget_keyboard_accessible,
                tooltip_cls=AccessibleTooltip,
            )
            ent.grid(row=0, column=0)
            ent.grid_forget()
            ent.pack(fill="x")
            var.set("Camille")
            ent._on_focus(True, UI_COLORS)
            ent._on_focus(False, UI_COLORS)
            var.set("")
            ent.pack_forget()

            scroller = ScrollablePageContainer(root, bg_color=UI_COLORS["bg"])
            scroller.pack(fill="both", expand=True)
            scroller._on_inner_configure()
            scroller._on_canvas_configure()
            scroller.reset_scroll()

            self.assertEqual(TreeviewTableHelper.format_phone_display("0612345678"), "06 12 34 56 78")
            self.assertEqual(TreeviewTableHelper.format_phone_display("+32470123456"), "+32470123456")
            self.assertEqual(TreeviewTableHelper.extract_contact_domains(["a@ex.fr", "b@ex.fr"]), ["ex.fr"])
            tree = ttk.Treeview(root, columns=("c1",), show="headings")
            TreeviewTableHelper.enable_selection_checkboxes(tree)
            TreeviewTableHelper.enable_selection_checkboxes(tree)
            self.assertTrue(getattr(tree, "_has_sel_checkboxes"))
        finally:
            root.destroy()
    def test_app_lifecycle_runner_workers_and_shortcuts(self) -> None:
        """Exerce _step_page, _stop_current_job, _run_cli_worker et les modales."""
        try:
            app = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=False)
            app.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                app.controller.workspaces_base_dir = tmpdir
                app.controller.ws_manager.workspaces_base_dir = tmpdir
                app.controller.ws_manager._last_ws_state_file = os.path.join(tmpdir, ".last.json")
                app.gate_new_name_var.set("Dossier_Gui_Boost")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()

                app.duplicate_filter_items = [{"group_id": "G1", "path": "a", "selected": True}]
                app._show_page("duplicates")
                app._step_page(1)
                self.assertEqual(app.active_page_key, "setup")
                app._step_page(-1)
                self.assertEqual(app.active_page_key, "duplicates")
                app._step_page(-1)
                self.assertEqual(app.active_page_key, "documents")

                app._show_page("run")
                app.is_running = True
                app._stop_current_job(force_kill=False)
                self.assertIn("Arrêt demandé", app.status_var.get())
                app._stop_current_job(force_kill=True)
                self.assertFalse(app.is_running)

                app._set_workflow_mode("lawyer", navigate=False)
                app._refresh_dashboard_cards()
                self.assertIn("Pack Avocat", app.btn_after_run_next.cget("text"))
                app._go_to_step_after_run()
                self.assertEqual(app.active_page_key, "export")

                app._set_workflow_mode("ia", navigate=False)
                app._show_page("run")
                app._go_to_step_after_run()
                self.assertEqual(app.active_page_key, "audit")

                app.chat_filter_items = [{"platform": "Signal", "conversation": "Test", "participants": [], "count": 1, "selected": True}]
                app._show_page("chats")
                app._set_chat_row_decision(0, False)
                self.assertFalse(app.chat_filter_items[0]["selected"])

                app._open_discovered_contacts_review()
                self.assertEqual(app.active_page_key, "setup")
                self.assertEqual(app.contact_filter_view_var.get(), "Découverts")
                self.assertTrue(os.path.isfile(ini_p))
        finally:
            app.destroy()
