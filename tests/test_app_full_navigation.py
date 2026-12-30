# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de navigation complète sur les pages de l'application AnonVault."""

import os
import tempfile
import tkinter as tk
import unittest
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAppFullNavigation(unittest.TestCase):
    """Parcourt toutes les étapes de l'application avec un dossier complet."""

    def test_full_app_pages_navigation_with_data(self) -> None:
        """Instancie l'application complète et parcourt toutes les pages."""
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
                app._refresh_gate_workspace_panel()
                app.gate_new_name_var.set("Dossier_Test_UI")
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
                        "Camille,Dupont,camille@exemple.invalid,0600000001\n"
                    )
                with open(
                    os.path.join(paths["sources_dir"], "sms.xml"), "w", encoding="utf-8"
                ) as f_s:
                    f_s.write(
                        '<?xml version="1.0"?><smses count="1">'
                        '<sms address="0600000001" date="1700000000000" type="1" '
                        'body="Salut" contact_name="Camille"/></smses>\n'
                    )
                with open(
                    os.path.join(paths["sources_dir"], "WhatsApp_Camille.txt"),
                    "w",
                    encoding="utf-8",
                ) as f_w:
                    f_w.write("[01/03/2026 10:00] Camille Dupont : Bonjour\n")
                with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_a:
                    f_a.write("Paul Martin = Paul M.\n")

                for page_k in (
                    "documents",
                    "duplicates",
                    "setup",
                    "sms",
                    "chats",
                    "mode",
                    "run",
                    "audit",
                    "contacts_export",
                    "export",
                    "deanon",
                    "dossier_builder",
                ):
                    app._show_page(page_k)
                    self.assertEqual(app.active_page_key, page_k)
                app._sort_contacts_by_column("domain")
                self.assertEqual(app.contact_sort_col, "domain")
                app._sort_sms_by_column("name")
                self.assertEqual(app.sms_sort_col, "name")
                app._sort_chats_by_column("platform")
                self.assertEqual(app.chat_sort_col, "platform")
                app._set_workflow_mode("lawyer", navigate=True)
                self.assertEqual(app.workflow_mode, "lawyer")
                app._adjust_font_scale(0.1)
                app._reset_font_scale()
                app._refresh_gate_workspace_panel()
                app._on_gate_segment_changed("open")
                self.assertEqual(app.gate_action_var.get(), "open")
                app._on_gate_segment_changed("create")
                self.assertEqual(app.gate_action_var.get(), "create")
            finally:
                release_shared_gui_app(app)


if __name__ == "__main__":
    unittest.main()
