# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur l'intégration DesktopAppKit et les branches GUI/services."""

import importlib
import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.gui_chat_preview_dialog import ChatConversationPreviewDialog
from doc_anonymizer.gui_startup_error import (
    run_with_optional_error_dialog,
    show_startup_error_dialog,
)
from doc_anonymizer.gui_widgets import (
    load_saved_ui_font_scale,
    save_ui_font_scale,
    set_screen_reader_mode,
    set_ui_font_scale,
)
from doc_anonymizer.sibling_bootstrap import (
    ensure_all_sibling_paths,
    ensure_sibling_path,
    resolve_sibling_paths,
)
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app

class TestDesktopAppKitBridgeAndCoverage(unittest.TestCase):
    """Couvre les ponts DesktopAppKit, aperçus chats et états d'exécution GUI."""

    def test_sibling_bootstrap_startup_error_and_scale_prefs(self) -> None:
        """Exerce sibling_bootstrap, gui_startup_error et la persistance du zoom."""
        paths = resolve_sibling_paths("DesktopAppKit")
        self.assertTrue(
            any("DesktopAppKit" in p or "desktop_app_kit" in p for p in paths)
        )
        ensure_sibling_path("DesktopAppKit", purge_cached_module=False)
        ensure_all_sibling_paths()

        with tempfile.TemporaryDirectory() as tmpdir:
            prefs_p = os.path.join(tmpdir, ".ui_preferences.json")
            save_ui_font_scale(prefs_p, 1.25)
            self.assertEqual(load_saved_ui_font_scale(prefs_p), 1.25)
            set_ui_font_scale(1.0, prefs_path=prefs_p)
            self.assertTrue(set_screen_reader_mode(True))
            self.assertFalse(set_screen_reader_mode(False))

            with patch(
                "doc_anonymizer.gui_startup_error._kit_show_error_dialog"
            ) as m_dlg:
                show_startup_error_dialog(RuntimeError("Boom"), "Trace", tmpdir)
                self.assertEqual(m_dlg.call_count, 1)
            with patch(
                "doc_anonymizer.gui_startup_error._kit_run_with_dialog",
                return_value=0,
            ) as m_run:
                rc = run_with_optional_error_dialog(
                    lambda: None, tmpdir, enable_gui_errors=True
                )
                self.assertEqual(rc, 0)
                self.assertEqual(m_run.call_count, 1)
    def test_chat_preview_service_and_dialog_branches(self) -> None:
        """Couvre ChatPreviewService et ChatConversationPreviewDialog."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_chat = os.path.join(tmpdir, "signal_chat.json")
            with open(json_chat, "w", encoding="utf-8") as f_js:
                f_js.write(
                    '{"title":"Groupe Test","messages":['
                    '{"sender_name":"Alice","timestamp_ms":1700000000000,"content":"Msg 1"},'
                    '{"sender_name":"Bob","timestamp_ms":1700000060000,"content":"Msg 2"},'
                    '{"sender_name":"Alice","timestamp_ms":1700000120000,"content":"Msg 3"}'
                    "]}"
                )
            prev = ChatPreviewService.load_preview_messages(json_chat, sample_size=1)
            self.assertGreaterEqual(prev["total"], 1)

            try:
                root = acquire_shared_gui_app(tmpdir)
            except tk.TclError as exc:
                self.skipTest(f"Headless : {exc}")
                return
            try:
                decisions: list[str] = []
                dlg = ChatConversationPreviewDialog(
                    root,
                    platform="Signal",
                    conversation="Conversation avec un titre volontairement très long pour test",
                    preview_data={
                        "total": 4,
                        "first": [
                            {"date": "01/03/2026 10:00", "sender": "Alice", "body": "Bonjour"}
                        ],
                        "last": [
                            {"date": "01/03/2026 10:05", "sender": "Bob", "body": "Au revoir"}
                        ],
                    },
                    on_keep=lambda: decisions.append("keep"),
                    on_exclude=lambda: decisions.append("exclude"),
                )
                dlg.update_idletasks()
                dlg._handle_keep()
                self.assertEqual(decisions, ["keep"])
            finally:
                release_shared_gui_app(root)

    def test_reload_ui_constants_and_core_pipeline_branches(self) -> None:
        """Couvre les constantes UI, actions GUI et branches pipeline."""
        import doc_anonymizer.gui_ai_prompt_templates as tpl_mod
        import doc_anonymizer.gui_page_titles as titles_mod
        import doc_anonymizer.gui_widgets as gw_mod
        from doc_anonymizer.config_manager import PipelineConfig
        from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
        from doc_anonymizer.workspace_manager import WorkspaceManager

        importlib.reload(tpl_mod)
        importlib.reload(titles_mod)
        importlib.reload(gw_mod)
        self.assertGreaterEqual(len(tpl_mod.AI_PROMPT_TEMPLATES), 6)
        self.assertIn("gate", titles_mod.PAGE_TITLES)

        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Edges")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            cfg = PipelineConfig(ini_p)
            cfg.enable_ocr = False
            cfg.enable_audio = False

            fb_html = os.path.join(paths["sources_dir"], "fb_msg.html")
            with open(fb_html, "w", encoding="utf-8") as f_fb:
                f_fb.write(
                    "<html><head><title>Salon Test</title></head><body>"
                    '<div class="pam _3-95 _2pi0 _2lej uiBoxWhite noborder">'
                    '<div class="_3-96 _2pio _2lek _2lel">Alice</div>'
                    '<div class="_3-96 _2let"><div>Bonjour</div></div>'
                    '<div class="_3-94 _2lem">10 mars 2026 à 12:00</div>'
                    "</div></body></html>"
                )
            rc = DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()
            self.assertIsNone(rc)
            self.assertTrue(os.path.isdir(paths["results_dir"]))
