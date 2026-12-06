# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des mécanismes internes GUI (colonnes, sélection, ingestion, runner)."""

import os
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_tree_columns import TreeviewColumnLayoutManager
import gui_anonymizer


class TestCoverageGuiInternals(unittest.TestCase):
    """Couvre les événements Treeview, ingestion, pré-scan et runner."""

    def test_treeview_helpers_and_column_events(self) -> None:
        """Exerce les cases à cocher, glisser clavier et menu de colonnes."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            tree = ttk.Treeview(root, columns=("a", "b"), show="headings")
            tree.heading("a", text="A")
            tree.heading("b", text="B")
            toggled: list[str] = []
            TreeviewTableHelper.bind_trackpad_safe_toggle(tree, toggled.append)
            TreeviewTableHelper.bind_row_context_menu(tree, lambda sel: [("Act", lambda: None), None])
            tree.insert("", "end", iid="r1", values=("1", "2"))
            tree.insert("", "end", iid="r2", values=("3", "4"))

            state = getattr(tree, "_space_drag_state", {})
            tree.focus("r1")
            state["on_space_press"]()
            tree.focus("r2")
            state["apply_range"]()
            self.assertIn("r2", tree.selection())
            state["on_space_release"]()

            mgr = getattr(tree, "_col_layout_mgr")
            self.assertIsInstance(mgr, TreeviewColumnLayoutManager)
            with patch("tkinter.Menu.tk_popup"):
                mgr.open_columns_menu(10, 10)
        finally:
            root.destroy()
    def test_app_ingest_prewarm_runner_and_lifecycle(self) -> None:
        """Exerce l'ingestion, le pré-scan étape 1, le runner et les raccourcis."""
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
                app.gate_new_name_var.set("Dossier_Internals")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()

                src_f = os.path.join(tmpdir, "doc.txt")
                with open(src_f, "w", encoding="utf-8") as f_s:
                    f_s.write("Contenu test\n")
                app._ingest_selected_paths([src_f])
                app.links_tree.selection_set(("0",))
                with patch.object(app, "_open_path_in_os"):
                    app._open_selected_linked_source()
                app._sync_docs_tasks = True
                app._trigger_silent_prewarm(force=True)
                app._advance_from_documents()

                app._show_page("run")
                app.is_running = True
                app._tick_startup_progress()
                app._append_log("=== SECONDE PASSE ===")
                app._on_job_finished(0, "full_with_contacts")
                self.assertFalse(app.is_running)

                with patch("doc_anonymizer.gui_runner_mixin.messagebox.askyesno", return_value=True):
                    app._confirm_and_reset_processing()

                app._show_page("deanon")
                fake_f = os.path.join(tmpdir, "ia_retour.txt")
                with open(fake_f, "w", encoding="utf-8") as f_ai:
                    f_ai.write("Camille D.\n")
                with patch("doc_anonymizer.gui_deanon_actions_mixin.filedialog.askopenfilenames", return_value=(fake_f,)):
                    app._select_deanon_files()
                with patch("doc_anonymizer.gui_deanon_actions_mixin.messagebox.showinfo"), patch.object(app, "_open_path_in_os"):
                    app._export_deanonymized_files()

                with patch.object(app, "_show_export_guide_popup"):
                    app._show_calendar_export_popup()
                    app._open_help_dialog(1)
                app._on_window_focus_in(MagicMock(widget=app))
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
