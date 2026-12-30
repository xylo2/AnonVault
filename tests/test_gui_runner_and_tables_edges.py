# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests rapides des mixins runner, progress et tables sans fenêtre Tcl/Tk."""

from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_runner_mixin import GuiRunnerMixin
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin


class _FastRunnerTableHost(GuiRunnerMixin, GuiSmsTableMixin, GuiChatTableMixin):
    """Hôte sans fenêtre Tk pour tester les logs, la progression et les tris."""

    def __init__(self) -> None:
        self._closing = False
        self.is_running = True
        self.current_proc = None
        self.active_page_key = "run"
        self.workflow_mode = "ia"
        self.log_visible = False
        self._log_sanitizer = None
        self._startup_pct = 2
        self.current_ini_var = SimpleNamespace(get=lambda: "fake.ini")  # type: ignore[assignment]
        self.status_var = SimpleNamespace(set=lambda v: setattr(self, "_status", v))  # type: ignore[assignment]
        self._status = ""
        self.run_progress_label_var = SimpleNamespace(
            get=lambda: self._prog_lbl, set=lambda v: setattr(self, "_prog_lbl", v)
        )
        self._prog_lbl = ""
        self.progress = MagicMock()
        self.btn_main_run = MagicMock()
        self.btn_fast_reanon = MagicMock()
        self.btn_stop = MagicMock()
        self.btn_after_run_next = MagicMock()
        self.btn_review_discovered = MagicMock()
        self.stat_vars = {
            k: SimpleNamespace(get=lambda: "0", set=lambda _v: None)
            for k in ("docs", "names", "coords", "ids", "locs")
        }
        self.controller = MagicMock()
        self.controller.load_dashboard_stats.return_value = {}
        self.controller.detect_zip_files.return_value = []
        self.sms_filter_items: list[dict] = []
        self.chat_filter_items: list[dict] = []
        self.shown_pages: list[str] = []

    def _refresh_audit_list(self) -> None:
        pass

    def _show_page(self, key: str) -> None:
        self.active_page_key = key
        self.shown_pages.append(key)


class TestGuiRunnerAndTablesEdges(unittest.TestCase):
    """Vérifie la progression Étape 6, le reset et les clés de tri SMS/Chats."""

    def test_runner_progress_second_pass_and_table_sort_keys(self) -> None:
        """Exerce _tick_startup_progress, _append_log, _on_job_finished et les tris."""
        host = _FastRunnerTableHost()
        host._tick_startup_progress()
        self.assertIn("3 %", host._prog_lbl)

        host._append_log("=== SECONDE PASSE ===")
        self.assertIn("Seconde passe", host._prog_lbl)

        host._append_log("[Anonymisation 1/2] note.txt")
        self.assertIn("50 %", host._prog_lbl)

        host.controller.count_discovered_contacts.return_value = 2
        host.controller.load_audit_candidates.return_value = [
            ("Paul Martin", "Paul M.")
        ]
        host._on_job_finished(0, "full_with_contacts")
        self.assertFalse(host.is_running)
        self.assertEqual(host.active_page_key, "audit")

        with patch(
            "doc_anonymizer.gui_runner_mixin.messagebox.askyesno", return_value=True
        ):
            host._confirm_and_reset_processing()
        self.assertIn("réinitialisé", host._prog_lbl.lower())

        host.sms_sort_col = "keep"
        self.assertEqual(
            host._sms_sort_key({"phone": "0600000001", "count": 3, "selected": True})[
                0
            ],
            0,
        )
        host.sms_sort_col = "phone"
        self.assertEqual(
            host._sms_sort_key({"phone": "0600000001", "count": 3})[0], "0600000001"
        )
        host.sms_sort_col = "name"
        self.assertTrue(
            host._sms_sort_key({"display_name": "[Numéro court] 3611", "count": 1})[0]
        )

        host.chat_sort_col = "keep"
        self.assertEqual(
            host._chat_sort_key({"selected": False, "count": 2, "conversation": "A"})[
                0
            ],
            1,
        )
        host.chat_sort_col = "participants"
        self.assertEqual(
            host._chat_sort_key({"participants": ["Alice", "Bob"], "count": 2})[0],
            "alice, bob",
        )


if __name__ == "__main__":
    unittest.main()
