# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests des mixins UI avec contrôleur réel et vérification disque."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from tests.gui_test_helpers import HeadlessMixinsHost, _make_var

def _setup_workspace_host(tmpdir: str) -> tuple[HeadlessMixinsHost, str, dict]:
    """Crée un dossier réel et un hôte headless branché sur AnonymizerGuiController."""
    os.makedirs(os.path.join(tmpdir, "data"), exist_ok=True)
    for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
        with open(os.path.join(tmpdir, "data", fn), "w", encoding="utf-8") as f_d:
            f_d.write("# Data\n")
    ctrl = AnonymizerGuiController(tmpdir)
    ini_p: str = ctrl.create_workspace("Dossier_Mixins_Reels")
    paths = ctrl.resolve_workspace_paths(ini_p)
    host = HeadlessMixinsHost(ini_p, controller=ctrl)
    host._persist_contact_filter_now = (  # type: ignore[method-assign]
        lambda: ctrl.save_contact_filter_selection(ini_p, host.contact_filter_items)
    )
    host._persist_sms_filter_now = (  # type: ignore[method-assign]
        lambda: ctrl.save_sms_number_filter_selection(ini_p, host.sms_filter_items)
    )
    return host, ini_p, paths

class TestUiMixinsCoverage(unittest.TestCase):
    """Couvre les actions contacts, SMS, désanonymisation et cycle de vie sur disque."""

    def test_contact_and_sms_selection_persists_to_disk(self) -> None:
        """Vérifie le cycle tri-state et l'écriture de contacts_decisions.json et sms_filter.json."""
        with tempfile.TemporaryDirectory(prefix="test_mixins_disk_") as tmpdir:
            host, _, paths = _setup_workspace_host(tmpdir)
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
            dec_file = os.path.join(paths["contacts_dir"], "contacts_decisions.json")
            with open(dec_file, "r", encoding="utf-8") as f_dec:
                saved_decisions = json.load(f_dec)
            self.assertEqual(saved_decisions.get("camille dupont"), "ignore")

            host._apply_contact_decision_batch("undecided")
            host._set_all_contacts_selected(True, exclusive=True)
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
            host._deselect_short_sms_numbers()
            wl_file = os.path.join(paths["contacts_dir"], "whitelist_contacts.json")
            with open(wl_file, "r", encoding="utf-8") as f_wl:
                saved_wl = json.load(f_wl)
            self.assertNotIn("0600000001", saved_wl)
            self.assertNotIn("3611", saved_wl)
            host._set_all_sms_numbers_selected(True)
            self.assertTrue(all(it["selected"] for it in host.sms_filter_items))

    def test_deanon_actions_and_lifecycle_navigation(self) -> None:
        """Vérifie la désanonymisation réelle et la navigation cycle de vie."""
        with tempfile.TemporaryDirectory(prefix="test_mixins_deanon_") as tmpdir:
            host, _, paths = _setup_workspace_host(tmpdir)
            with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
                json.dump(
                    {"Camille Dupont": {"alias": "Camille D.", "real_name": "Camille Dupont"}},
                    f_m,
                )
            ai_p = os.path.join(tmpdir, "retour.txt")
            with open(ai_p, "w", encoding="utf-8") as f_a:
                f_a.write("Camille D. a écrit.\n")
            host.deanon_files = [ai_p]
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
