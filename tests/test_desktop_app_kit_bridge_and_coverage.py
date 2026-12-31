# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests d'intégration DesktopAppKit, aperçus chats et pipeline Messenger."""

import os
import tempfile
import tkinter as tk
import unittest
import desktop_app_kit as _gw
from desktop_app_kit import (
    load_saved_ui_font_scale,
    save_ui_font_scale,
    set_screen_reader_mode,
    set_ui_font_scale,
)
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_ai_prompt_templates import AI_PROMPT_TEMPLATES
from doc_anonymizer.gui_chat_preview_dialog import ChatConversationPreviewDialog
from doc_anonymizer.gui_page_titles import PAGE_TITLES
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import (
    acquire_shared_gui_app,
    headless_x11_guards,
    release_shared_gui_app,
)


class TestDesktopAppKitBridgeAndCoverage(unittest.TestCase):
    """Couvre l'intégration directe DesktopAppKit, aperçus chats et pipeline."""

    def test_ui_scale_and_screen_reader_persistence(self) -> None:
        """Vérifie la persistance du facteur de zoom et le mode lecteur d'écran."""
        prev_sr: bool = _gw.SCREEN_READER_MODE
        prev_scale: float = _gw.UI_FONT_SCALE
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                prefs_p = os.path.join(tmpdir, ".ui_preferences.json")
                save_ui_font_scale(prefs_p, 1.25)
                self.assertEqual(load_saved_ui_font_scale(prefs_p), 1.25)
                set_ui_font_scale(1.0, prefs_path=prefs_p)
                self.assertEqual(load_saved_ui_font_scale(prefs_p), 1.0)
                self.assertTrue(set_screen_reader_mode(True))
                self.assertFalse(set_screen_reader_mode(False))
        finally:
            set_ui_font_scale(prev_scale)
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

            with headless_x11_guards():
                try:
                    root = acquire_shared_gui_app(tmpdir)
                except tk.TclError as exc:
                    self.skipTest(f"Headless : {exc}")
                    return
                try:
                    decisions: list[str] = []
                    long_title: str = (
                        "Conversation avec un titre volontairement tres long"
                    )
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


if __name__ == "__main__":
    unittest.main()
