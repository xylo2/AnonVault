# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests rapides des mixins runner, progress et tables sur hôte headless partagé."""

import unittest
from unittest.mock import patch
from tests.gui_test_helpers import HeadlessMixinsHost


class TestGuiRunnerAndTablesEdges(unittest.TestCase):
    """Vérifie la progression Étape 6, le reset et les clés de tri SMS/Chats."""

    def test_runner_progress_second_pass_and_reset(self) -> None:
        """Exerce _tick_startup_progress, _append_log, _on_job_finished et le reset."""
        host = HeadlessMixinsHost("fake.ini")
        host.is_running = True
        host.active_page_key = "run"
        host._tick_startup_progress()
        self.assertIn("3 %", host.run_progress_label_var.get())

        host._append_log("=== SECONDE PASSE ===")
        self.assertIn("Seconde passe", host.run_progress_label_var.get())

        host._append_log("[Anonymisation 1/2] note.txt")
        self.assertIn("50 %", host.run_progress_label_var.get())

        host.controller.load_dashboard_stats.return_value = {}
        host.controller.detect_zip_files.return_value = []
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
        self.assertIn("réinitialisé", host.run_progress_label_var.get().lower())

    def test_sms_and_chat_table_sort_keys(self) -> None:
        """Vérifie les clés de tri des tableaux SMS et messageries."""
        host = HeadlessMixinsHost()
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
