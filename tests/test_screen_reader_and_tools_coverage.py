# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés du mode lecteur d'écran (branches Tk natives) et outils CLI."""

import importlib.util
import os
import tempfile
import tkinter as tk
import unittest
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.config_manager import PipelineConfig
import gui_anonymizer

_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool(name: str):
    """Charge un script depuis AnonVault/tools/."""
    spec = importlib.util.spec_from_file_location(f"t_{name}", os.path.join(_ROOT, "tools", f"{name}.py"))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestScreenReaderAndToolsCoverage(unittest.TestCase):
    """Couvre les branches SCREEN_READER_MODE=True et les outils CLI restants."""

    def test_screen_reader_mode_builds_all_native_tk_pages(self) -> None:
        """Active SCREEN_READER_MODE et construit tous les écrans en widgets Tk natifs."""
        prev_sr: bool = _gw.SCREEN_READER_MODE
        _gw.set_screen_reader_mode(True)
        try:
            app = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=False)
            app.withdraw()
        except tk.TclError:
            _gw.set_screen_reader_mode(prev_sr)
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                app.controller.workspaces_base_dir = tmpdir
                app.controller.ws_manager.workspaces_base_dir = tmpdir
                app.controller.ws_manager._last_ws_state_file = os.path.join(tmpdir, ".last.json")
                app.gate_new_name_var.set("Dossier_SR")
                app._confirm_gate_and_workspace()
                for page_k in ("documents", "duplicates", "setup", "sms", "chats", "mode", "run", "audit", "contacts_export", "export", "deanon", "dossier_builder"):
                    app._show_page(page_k)
                    self.assertEqual(app.active_page_key, page_k)
                app._open_workspace_settings_dialog()
                dialogs = [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)]
                self.assertEqual(len(dialogs), 1)
                for w in dialogs:
                    w.destroy()
        finally:
            app.destroy()
            _gw.set_screen_reader_mode(prev_sr)
    def test_cli_tools_check_rules_icon_and_sync(self) -> None:
        """Exerce check_code_rules, generate_app_icon, sync_contacts et copy_unmasked."""
        rules_mod = _load_tool("check_code_rules")
        icon_mod = _load_tool("generate_app_icon")
        sync_mod = _load_tool("sync_contacts")
        copy_mod = _load_tool("copy_unmasked_transcriptions")
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_py = os.path.join(tmpdir, "bad.py")
            with open(bad_py, "w", encoding="utf-8") as f_b:
                f_b.write("def foo():\n    return 1\n")
            self.assertTrue(rules_mod._auto_insert_missing_docstrings(bad_py))
            png_p, ico_p = icon_mod.AppIconGenerator.export_icons(output_dir=tmpdir)
            self.assertTrue(os.path.isfile(png_p) and os.path.isfile(ico_p))
            src_c = os.path.join(tmpdir, "src_contacts.txt")
            dst_c = os.path.join(tmpdir, "out", "contacts.txt")
            with open(src_c, "w", encoding="utf-8") as f_c:
                f_c.write("Camille Dupont = Camille D.\n")
            sync_mod.ContactsSynchronizer.merge_and_sync(src_c, dst_c)
            self.assertTrue(os.path.isfile(dst_c))
            ini_p = os.path.join(tmpdir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[paths]\n")
            copier = copy_mod.UnmaskedTranscriptionCopier(PipelineConfig(ini_p), output_dir=os.path.join(tmpdir, "unmasked"))
            self.assertEqual(copier.copy_from_targets([]), (0, 0))


if __name__ == "__main__":
    unittest.main()
