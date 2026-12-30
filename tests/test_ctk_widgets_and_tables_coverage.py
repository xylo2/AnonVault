# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des widgets CTk/Tk, tris de tableaux, pagination et filtres."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from desktop_app_kit import theme as _dak_theme
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


def _seed_workspace_samples(paths: dict[str, str]) -> None:
    """Crée des sources minimales CSV, SMS, WhatsApp et audit."""
    with open(
        os.path.join(paths["input_contacts_dir"], "contacts.csv"),
        "w",
        encoding="utf-8",
    ) as f_c:
        f_c.write(
            "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value\n"
            "Alice,Leroy,alice@exemple.invalid,0600000011\n"
            "Bob,Martin,bob@autre.invalid,0600000022\n"
        )
    with open(
        os.path.join(paths["sources_dir"], "sms.xml"), "w", encoding="utf-8"
    ) as f_s:
        f_s.write(
            '<?xml version="1.0"?><smses count="2">'
            '<sms address="0600000011" date="1700000000000" type="1" '
            'body="Salut" contact_name="Alice"/>'
            '<sms address="38000" date="1700003600000" type="1" body="Code"/>'
            "</smses>\n"
        )
    with open(
        os.path.join(paths["sources_dir"], "WhatsApp_Alice.txt"),
        "w",
        encoding="utf-8",
    ) as f_w:
        f_w.write("[01/03/2026 10:00] Alice Leroy : Bonjour\n")
    with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_a:
        f_a.write("Marc Petit = Marc P.\n")


class TestCtkWidgetsAndTablesCoverage(unittest.TestCase):
    """Couvre les branches CTk (SCREEN_READER_MODE=False) et les tris/filtres."""

    def test_ctk_mode_full_ui_and_table_sorting_branches(self) -> None:
        """Exerce l'interface avec SCREEN_READER_MODE=False et les tris."""
        prev_sr: bool = _dak_theme.SCREEN_READER_MODE
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir)
            except tk.TclError:
                _dak_theme.set_screen_reader_mode(prev_sr)
                self.skipTest("Affichage Tkinter indisponible")
                return
            _dak_theme.set_screen_reader_mode(False)
            try:
                app.controller.ws_manager._last_ws_state_file = os.path.join(
                    tmpdir, ".last.json"
                )
                app._refresh_gate_workspace_panel()
                app.gate_new_name_var.set("Dossier_CTk_Full")
                app._confirm_gate_and_workspace()
                paths = app.controller.resolve_workspace_paths(
                    app.current_ini_var.get()
                )
                _seed_workspace_samples(paths)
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

                app._show_page("setup")
                for col in ("keep", "alias", "domain", "count"):
                    app._sort_contacts_by_column(col)
                    app._sort_contacts_by_column(col)
                app._change_contact_page(1)
                app._change_contact_page(-1)
                app._show_page("sms")
                app._sort_sms_by_column("count")
                app._show_page("chats")
                app._sort_chats_by_column("count")

                app._adjust_font_scale(0.1)
                self.assertAlmostEqual(_dak_theme.UI_FONT_SCALE, 1.1)
                app._reset_font_scale()
                self.assertAlmostEqual(_dak_theme.UI_FONT_SCALE, 1.0)
                with patch("tkinter.messagebox.showinfo"):
                    app._show_export_guide_popup()
                    dialogs = [
                        w for w in app.winfo_children() if isinstance(w, tk.Toplevel)
                    ]
                    self.assertEqual(len(dialogs), 1)
                    for w in dialogs:
                        w.destroy()
            finally:
                release_shared_gui_app(app)
                _dak_theme.set_screen_reader_mode(prev_sr)


if __name__ == "__main__":
    unittest.main()
