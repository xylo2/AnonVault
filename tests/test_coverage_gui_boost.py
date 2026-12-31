# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sans mocks pour remonter la couverture des mixins GUI."""

import os
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from desktop_app_kit import ScrollablePageContainer, UI_COLORS, make_modern_entry
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestCoverageGuiBoost(unittest.TestCase):
    """Couvre les branches GUI restantes de lifecycle, runner, ingest et widgets."""

    def test_entry_scroll_container_and_table_helpers(self) -> None:
        """Exerce LabeledModernEntry, ScrollablePageContainer et TreeviewTableHelper."""
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                self.skipTest("Affichage Tkinter indisponible")
                return
            host = tk.Toplevel(app)
            host.withdraw()
            try:
                var = tk.StringVar()
                ent = make_modern_entry(
                    host, var, width=200, placeholder="Rechercher un contact"
                )
                ent.grid(row=0, column=0)
                ent.grid_forget()
                ent.pack(fill="x")
                var.set("Camille")
                ent._on_focus(True, UI_COLORS)
                ent._on_focus(False, UI_COLORS)
                var.set("")
                ent.pack_forget()

                scroller = ScrollablePageContainer(host, bg_color=UI_COLORS["bg"])
                scroller.pack(fill="both", expand=True)
                scroller._on_inner_configure()
                scroller._on_canvas_configure()
                scroller.reset_scroll()

                self.assertEqual(
                    TreeviewTableHelper.format_phone_display("0612345678"),
                    "06 12 34 56 78",
                )
                self.assertEqual(
                    TreeviewTableHelper.format_phone_display("+32470123456"),
                    "+32470123456",
                )
                self.assertEqual(
                    TreeviewTableHelper.extract_contact_domains(["a@ex.fr", "b@ex.fr"]),
                    ["ex.fr"],
                )
                tree = ttk.Treeview(host, columns=("c1",), show="headings")
                TreeviewTableHelper.enable_selection_checkboxes(tree)
                TreeviewTableHelper.enable_selection_checkboxes(tree)
                self.assertTrue(getattr(tree, "_has_sel_checkboxes"))
            finally:
                host.destroy()
                release_shared_gui_app(app)
    def test_navigation_and_job_stop_lifecycle(self) -> None:
        """Exerce la navigation pas-à-pas (_step_page) et l'arrêt d'exécution."""
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                self.skipTest("Affichage Tkinter indisponible")
                return
            try:
                app.controller.ws_manager._last_ws_state_file = os.path.join(
                    tmpdir, ".last.json"
                )
                app.gate_new_name_var.set("Dossier_Gui_Nav")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()
                paths = app.controller.resolve_workspace_paths(ini_p)

                for name in ("dup_1.txt", "dup_2.txt"):
                    with open(
                        os.path.join(paths["sources_dir"], name), "w", encoding="utf-8"
                    ) as f_d:
                        f_d.write("Contenu identique doublon.\n")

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
            finally:
                release_shared_gui_app(app)

    def test_workflow_mode_next_step_and_chat_decision(self) -> None:
        """Exerce la transition post-anonymisation selon le mode et le tri chats."""
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                self.skipTest("Affichage Tkinter indisponible")
                return
            try:
                app.controller.ws_manager._last_ws_state_file = os.path.join(
                    tmpdir, ".last.json"
                )
                app.gate_new_name_var.set("Dossier_Gui_Flow")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()

                app._set_workflow_mode("lawyer", navigate=False)
                app._refresh_dashboard_cards()
                self.assertIn("Pack Avocat", app.btn_after_run_next.cget("text"))
                app._go_to_step_after_run()
                self.assertEqual(app.active_page_key, "export")

                app._set_workflow_mode("ia", navigate=False)
                app._show_page("run")
                app._go_to_step_after_run()
                self.assertEqual(app.active_page_key, "audit")

                app._show_page("chats")
                app.chat_filter_items = [
                    {
                        "platform": "Signal",
                        "conversation": "Test",
                        "participants": [],
                        "count": 1,
                        "selected": True,
                    }
                ]
                app._set_chat_row_decision(0, False)
                self.assertFalse(app.chat_filter_items[0]["selected"])

                app._open_discovered_contacts_review()
                self.assertEqual(app.active_page_key, "setup")
                self.assertEqual(app.contact_filter_view_var.get(), "Découverts")
                self.assertTrue(os.path.isfile(ini_p))
            finally:
                release_shared_gui_app(app)


if __name__ == "__main__":
    unittest.main()
