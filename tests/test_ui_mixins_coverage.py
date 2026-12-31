# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des mixins UI (contacts, désanonymisation, SMS, cycle de vie)."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from tests.gui_test_helpers import HeadlessMixinsHost, _make_var


class TestUiMixinsCoverage(unittest.TestCase):
    """Couvre les actions contacts, SMS, désanonymisation et cycle de vie."""

    def test_contact_and_sms_selection_actions(self) -> None:
        """Vérifie le cycle tri-state des contacts et les bascules SMS."""
        host = HeadlessMixinsHost()
        host.sms_filter_tree.selection.return_value = ()
        host.sms_min_msg_var = _make_var("Tous")
        host.sms_filter_view_var = _make_var("Tous")
        host.sms_filter_search_var = _make_var("")
        host.contact_filter_items = [
            {
                "display_name": "Camille Dupont",
                "identifiers": ["0600000001"],
                "decision": "undecided",
                "selected": True,
            },
            {
                "display_name": "Sophie Martin",
                "identifiers": ["0600000002"],
                "decision": "keep",
                "selected": True,
            },
        ]
        host.contacts_filter_tree.selection.return_value = ("0",)
        host._toggle_contact_row_by_id("0")
        self.assertEqual(host.contact_filter_items[0]["decision"], "keep")
        host._toggle_selected_contact_filter()
        self.assertEqual(host.contact_filter_items[0]["decision"], "ignore")
        host._apply_contact_decision_batch("undecided")
        self.assertEqual(host.contact_filter_items[0]["decision"], "undecided")
        host._set_all_contacts_selected(True, exclusive=True)
        self.assertTrue(host.contact_filter_items[0]["selected"])
        host._select_all_visible_contacts()

        host.sms_filter_items = [
            {
                "phone": "0600000001",
                "display_name": "Camille",
                "count": 5,
                "is_short": False,
                "selected": True,
            },
            {
                "phone": "3611",
                "display_name": "Automate",
                "count": 2,
                "is_short": True,
                "selected": True,
            },
        ]
        host._toggle_sms_row_by_id("0")
        self.assertFalse(host.sms_filter_items[0]["selected"])
        host._deselect_short_sms_numbers()
        self.assertFalse(host.sms_filter_items[1]["selected"])
        host._set_all_sms_numbers_selected(True)
        self.assertTrue(all(it["selected"] for it in host.sms_filter_items))
    def test_deanon_actions_and_lifecycle_navigation(self) -> None:
        """Vérifie l'édition des propositions de désanonymisation et _step_page."""
        host = HeadlessMixinsHost()
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "config.ini")
            ai_p = os.path.join(tmpdir, "retour.txt")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[paths]\n")
            with open(ai_p, "w", encoding="utf-8") as f_a:
                f_a.write("Camille D. a écrit.\n")
            host.current_ini_var.set(ini_p)
            host.deanon_files = [ai_p]
            host.controller.analyze_ai_files_for_deanonymization.return_value = (
                [
                    {
                        "token": "Camille D.",
                        "proposed": "Camille Dupont",
                        "status": "Proposé",
                        "count": 1,
                        "context": "...",
                        "apply": True,
                        "alternatives": ["Camille Dupont"],
                    }
                ],
                "Camille D. a écrit.",
                [ai_p],
            )
            host._run_deanon_analysis()
            self.assertEqual(len(host.deanon_proposals), 1)
            host.deanon_tree.selection.return_value = ("0",)
            host._on_deanon_row_selected()
            host.deanon_edit_val_var.set("Camille Dupont")
            host._apply_deanon_row_edit()
            host._toggle_deanon_row_apply()
            host._clear_deanon_files()
            self.assertEqual(host.deanon_proposals, [])

        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
            ["0612345678", "+33 6 12 34 56 78", "Test@Exemple.Invalid"]
        )
        self.assertEqual(phones_s, "06 12 34 56 78")
        self.assertEqual(emails_s, "Test@Exemple.Invalid")

        host._step_page(1)
        self.assertEqual(host.active_page_key, "sms")
        with patch.object(host, "destroy", create=True):
            host._on_close_requested()


if __name__ == "__main__":
    unittest.main()
