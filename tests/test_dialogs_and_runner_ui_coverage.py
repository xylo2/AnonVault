# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des modales (guides, aperçu Avant/Après), dropdown et runner UI."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_dialogs import BeforeAfterPreviewDialog, ExportGuideDialog
from doc_anonymizer.gui_dropdown import CleanDropdown
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestDialogsAndRunnerUiCoverage(unittest.TestCase):
    """Couvre ExportGuideDialog, BeforeAfterPreviewDialog, CleanDropdown et runner UI."""

    def test_export_guide_and_before_after_dialogs(self) -> None:
        """Ouvre les modales d'aide et d'aperçu Avant/Après et teste leurs onglets."""
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                self.skipTest("Affichage Tkinter indisponible")
                return
            host = tk.Toplevel(app)
            host.withdraw()
            try:
                with patch.object(ExportGuideDialog, "grab_set"):
                    guide = ExportGuideDialog(host, initial_tab=0)
                    for idx in range(len(ExportGuideDialog.TABS)):
                        guide.select_tab(idx)
                    guide.destroy()

                approved = []
                excluded = []
                occs = [
                    {
                        "file_label": "2026-03/Documents/note.txt",
                        "line_num": "12",
                        "matched_term": "Camille Dupont",
                        "raw_excerpt": "Bonjour Camille Dupont ce matin.",
                        "anon_excerpt": "Bonjour Camille D. ce matin.",
                    }
                ]
                with patch.object(BeforeAfterPreviewDialog, "grab_set"):
                    dlg = BeforeAfterPreviewDialog(
                        host,
                        "Camille Dupont",
                        "Camille D.",
                        occs,
                        on_approve=lambda: approved.append(True),
                        on_exclude=lambda: excluded.append(True),
                    )
                    dlg._handle_approve()
                    self.assertEqual(approved, [True])

                    dlg2 = BeforeAfterPreviewDialog(
                        host,
                        "Inconnu",
                        "I.",
                        [],
                        on_approve=lambda: approved.append(True),
                        on_exclude=lambda: excluded.append(True),
                    )
                    dlg2._handle_exclude()
                    self.assertEqual(excluded, [True])

                var_dd = tk.StringVar(value="Option 1")
                dd = CleanDropdown(
                    host, var_dd, [f"Option {i}" for i in range(1, 15)], width=160
                )
                dd._set_hover(True)
                dd._set_hover(False)
                dd._choose("Option 3")
                self.assertEqual(var_dd.get(), "Option 3")
                dd.configure(values=["A", "B"], width=200)
                dd.set("B")
                self.assertEqual(dd.get(), "B")
            finally:
                host.destroy()
                release_shared_gui_app(app)
    def test_app_runner_progress_ingest_and_duplicates_ui(self) -> None:
        """Exerce les logs anonymisés, les compteurs et les actions doublons de l'app."""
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
                app.gate_new_name_var.set("Dossier_Runner_UI")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()
                paths = app.controller.resolve_workspace_paths(ini_p)

                ext_f = os.path.join(tmpdir, "piece_externe.txt")
                with open(ext_f, "w", encoding="utf-8") as f_e:
                    f_e.write("Pièce externe de test\n")
                app._ingest_selected_paths([ext_f])
                app._select_all_linked_sources()
                self.assertEqual(len(app.links_tree.selection()), 1)

                app._show_page("run")
                app._toggle_log_panel()
                self.assertTrue(app.log_visible)
                app._append_log(
                    '[STATS_LIVE] {"docs": 3, "names": 5, "coords": 2, "ids": 1, "locs": 4}'
                )
                self.assertEqual(app.stat_vars["docs"].get(), "3")
                self.assertEqual(app.stat_vars["names"].get(), "5")
                app._append_log("[1/3] Extrait : piece_externe.txt")
                self.assertIn("33 %", app.run_progress_label_var.get())
                app._append_log("[Anonymisation 2/3] piece_externe.txt")
                self.assertIn("67 %", app.run_progress_label_var.get())
                app._toggle_log_panel()
                self.assertFalse(app.log_visible)

                app.duplicate_filter_items = [
                    {
                        "group_id": "Groupe 01",
                        "path": os.path.join(paths["sources_dir"], "a", "x.pdf"),
                        "filename": "x.pdf",
                        "size_display": "10 Ko",
                        "selected": True,
                    },
                    {
                        "group_id": "Groupe 01",
                        "path": os.path.join(paths["sources_dir"], "b", "x.pdf"),
                        "filename": "x.pdf",
                        "size_display": "10 Ko",
                        "selected": False,
                    },
                ]
                app._show_page("duplicates")
                app._toggle_duplicate_row_by_id("1")
                self.assertTrue(app.duplicate_filter_items[1]["selected"])
                app._reset_default_duplicates_selection()
                self.assertFalse(app.duplicate_filter_items[1]["selected"])
                app._prioritize_duplicate_folder()
                app._ignore_duplicate_folder()
            finally:
                release_shared_gui_app(app)


if __name__ == "__main__":
    unittest.main()
