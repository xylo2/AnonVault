# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests rapides des flux GUI (audit, exports, filtres et raccourcis)."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from desktop_app_kit.tree_columns import TreeviewColumnLayoutManager
from doc_anonymizer import gui_widgets as _gw
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestCoverageGuiFlows(unittest.TestCase):
    """Couvre les interactions GUI secondaires en exécution rapide."""

    def test_gui_filters_audit_and_exports(self) -> None:
        """Exerce les filtres contacts/SMS, l'audit et les exports rapides."""
        prev_sr: bool = _gw.SCREEN_READER_MODE
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                _gw.set_screen_reader_mode(prev_sr)
                self.skipTest("Affichage Tkinter indisponible")
                return
            _gw.set_screen_reader_mode(True)
            try:
                app.controller.ws_manager._last_ws_state_file = os.path.join(
                    tmpdir, ".last.json"
                )
                app.gate_new_name_var.set("Dossier_Flows_UI")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()
                paths = app.controller.resolve_workspace_paths(ini_p)

                with open(
                    os.path.join(paths["input_contacts_dir"], "contacts.csv"),
                    "w",
                    encoding="utf-8",
                ) as f_c:
                    f_c.write(
                        "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value\n"
                        "Alice,Leroy,alice@exemple.invalid,0600000011\n"
                    )
                with open(
                    os.path.join(paths["sources_dir"], "sms.xml"), "w", encoding="utf-8"
                ) as f_s:
                    f_s.write(
                        '<?xml version="1.0"?><smses count="1">'
                        '<sms address="0600000011" date="1700000000000" type="1" '
                        'body="Coucou" contact_name="Alice"/></smses>\n'
                    )
                with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_a:
                    f_a.write("Marc Petit = Marc P.\nJean Faux = Jean F.\n")
                app._show_page("setup")
                app.ent_contact_search.insert(0, "Alice")
                app._on_contact_search_typed()
                app._clear_active_search()
                app._select_all_visible_contacts()
                app._build_contact_context_menu(("0",))
                app._save_contact_filter_and_continue()
                self.assertEqual(app.active_page_key, "sms")

                app._show_page("audit")
                app._select_all_audit_rows()
                app._approve_selected_audit()
                self.assertEqual(app.audit_tree.get_children(), ())

                app._show_page("contacts_export")
                with patch(
                    "doc_anonymizer.gui_contacts_export_page.messagebox.showinfo"
                ) as m_help:
                    app._show_contacts_export_help_popup()
                    m_help.assert_called_once()
                out_csv = os.path.join(tmpdir, "clean_contacts.csv")
                with patch(
                    "doc_anonymizer.gui_contacts_export_page.filedialog.asksaveasfilename",
                    return_value=out_csv,
                ):
                    app._export_clean_contacts_roster_ui()
                self.assertTrue(os.path.isfile(out_csv))

                app._show_page("export")
                with patch(
                    "doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"
                ) as m_copy:
                    app._copy_selected_prompt()
                    m_copy.assert_called_once()
                mgr = getattr(app.contacts_filter_tree, "_col_layout_mgr", None)
                if isinstance(mgr, TreeviewColumnLayoutManager):
                    mgr.auto_fit_column("alias")
                    mgr.reset_to_default()
            finally:
                release_shared_gui_app(app)
                _gw.set_screen_reader_mode(prev_sr)


if __name__ == "__main__":
    unittest.main()
