# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests d'intégration DesktopAppKit, aperçus chats et pipeline Messenger."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_ai_prompt_templates import AI_PROMPT_TEMPLATES
from doc_anonymizer.gui_chat_preview_dialog import ChatConversationPreviewDialog
from doc_anonymizer.gui_page_titles import PAGE_TITLES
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
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.sibling_bootstrap import (
    ensure_all_sibling_paths,
    ensure_sibling_path,
    resolve_sibling_paths,
)
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app

class TestDesktopAppKitBridgeAndCoverage(unittest.TestCase):
    """Couvre les ponts DesktopAppKit, aperçus chats et pipeline bout-en-bout."""

    def test_sibling_bootstrap_startup_error_and_scale_prefs(self) -> None:
        """Exerce sibling_bootstrap, gui_startup_error et la persistance du zoom."""
        paths = resolve_sibling_paths("DesktopAppKit")
        self.assertTrue(
            any("DesktopAppKit" in p or "desktop_app_kit" in p for p in paths)
        )
        ensure_sibling_path("DesktopAppKit", purge_cached_module=False)
        ensure_all_sibling_paths()

        prev_sr: bool = _gw.SCREEN_READER_MODE
        try:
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
        finally:
            set_screen_reader_mode(True if os.name != "nt" else prev_sr)

    def test_chat_preview_service_and_dialog_branches(self) -> None:
        """Couvre ChatPreviewService et ChatConversationPreviewDialog."""
        with tempfile.TemporaryDirectory() as tmpdir:
            json_chat = os.path.join(tmpdir, "signal_chat.json")
            with open(json_chat, "w", encoding="utf-8") as f_js:
                f_js.write(
                    '{"title":"Groupe Test","messages":['
                    '{"sender_name":"Alice","timestamp_ms":1700000000000,"content":"M1"},'
                    '{"sender_name":"Bob","timestamp_ms":1700000060000,"content":"M2"},'
                    '{"sender_name":"Alice","timestamp_ms":1700000120000,"content":"M3"}'
                    "]}"
                )
            prev = ChatPreviewService.load_preview_messages(json_chat, sample_size=1)
            self.assertEqual(prev["total"], 3)

            try:
                root = acquire_shared_gui_app(tmpdir)
            except tk.TclError as exc:
                self.skipTest(f"Headless : {exc}")
                return
            try:
                decisions: list[str] = []
                long_title: str = "Conversation avec un titre volontairement tres long"
                dlg = ChatConversationPreviewDialog(
                    root,
                    platform="Signal",
                    conversation=long_title,
                    preview_data={
                        "total": 4,
                        "first": [
                            {
                                "date": "01/03/2026 10:00",
                                "sender": "Alice",
                                "body": "Bonjour",
                            }
                        ],
                        "last": [
                            {
                                "date": "01/03/2026 10:05",
                                "sender": "Bob",
                                "body": "Au revoir",
                            }
                        ],
                    },
                    on_keep=lambda: decisions.append("keep"),
                    on_exclude=lambda: decisions.append("exclude"),
                )
                dlg.event_generate("<Configure>", width=700, height=500)
                dlg._handle_keep()
                self.assertEqual(decisions, ["keep"])
            finally:
                release_shared_gui_app(root)

    def test_prompt_templates_and_messenger_pipeline_anonymization(self) -> None:
        """Vérifie la cohérence des prompts IA et l'anonymisation bout-en-bout."""
        self.assertGreaterEqual(len(AI_PROMPT_TEMPLATES), 6)
        self.assertIn("gate", PAGE_TITLES)

        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Edges")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
                f_c.write("Alice Martin = Alice M.\n")
            cfg = PipelineConfig(ini_p)
            cfg.enable_ocr = False
            cfg.enable_audio = False
            cfg.extraction_workers = 1

            note_txt = os.path.join(paths["sources_dir"], "2026-03-10_note.txt")
            with open(note_txt, "w", encoding="utf-8") as f_txt:
                f_txt.write("Compte-rendu avec Alice Martin le 10/03/2026.\n")
            DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()
            produced = [
                os.path.join(dp, fn)
                for dp, _, files in os.walk(paths["results_dir"])
                for fn in files
                if fn.endswith(".txt")
            ]
            self.assertTrue(produced)
            with open(produced[0], "r", encoding="utf-8") as f_res:
                content: str = f_res.read()
                self.assertIn("Alice M.", content)
                self.assertNotIn("Alice Martin", content)
