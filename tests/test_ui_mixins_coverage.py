# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des mixins UI (contacts, désanonymisation, SMS, cycle de vie)."""

import os
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.gui_contact_actions_mixin import GuiContactActionsMixin
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_sms_actions_mixin import GuiSmsActionsMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin


class _UiMixinsHost(
    GuiContactActionsMixin,
    GuiDeanonActionsMixin,
    GuiSmsActionsMixin,
    GuiWindowLifecycleMixin,
    tk.Frame,
):
    """Hôte léger exposant les mixins UI sur un même widget Frame."""

    def __init__(self, root: tk.Tk) -> None:
        """Initialise les variables, arbres et contrôleurs factices."""
        super().__init__(root)
        self._closing = False
        self.is_running = False
        self.current_proc = None
        self.active_page_key = "setup"
        self.current_ini_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="")
        self._ui_prefs_file = ""
        self._last_focus_refresh_ts = 0.0
        self.nav_buttons = {"gate": None, "documents": None, "setup": None, "sms": None}
        self.controller = MagicMock()
        self.contact_filter_items = [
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
        self.contacts_filter_tree = ttk.Treeview(
            root, columns=("keep",), show="headings"
        )
        for idx in range(len(self.contact_filter_items)):
            self.contacts_filter_tree.insert("", "end", iid=str(idx), values=("?",))
        self.sms_filter_items = [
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
        self.sms_filter_tree = ttk.Treeview(root, columns=("keep",), show="headings")
        for idx in range(len(self.sms_filter_items)):
            self.sms_filter_tree.insert("", "end", iid=str(idx), values=("✓",))

        self.deanon_files = []
        self.deanon_proposals = []
        self.deanon_files_var = tk.StringVar(value="")
        self.deanon_edit_val_var = tk.StringVar(value="")
        self.deanon_alt_var = tk.StringVar(value="")
        self.deanon_tree = ttk.Treeview(
            root, columns=("apply", "token", "proposed"), show="headings"
        )

    @staticmethod
    def _contact_decision(item: dict) -> str:
        """Retourne la décision courante du contact."""
        return str(item.get("decision") or "undecided")

    @staticmethod
    def _is_short_sms_item(item: dict) -> bool:
        """Retourne True si la ligne SMS correspond à un numéro court."""
        return bool(item.get("is_short"))

    @staticmethod
    def _get_sms_min_messages() -> int:
        """Retourne le seuil minimal de messages SMS."""
        return 0

    @staticmethod
    def _matches_search_query(_q: str, *_fields: str) -> bool:
        """Accepte toutes les lignes dans le test unitaire."""
        return True

    def _iter_filtered_contacts(self) -> list:
        """Retourne tous les contacts indexés."""
        return list(enumerate(self.contact_filter_items))

    def _render_contact_filter_tree(self, reset_scroll: bool = False) -> None:
        """No-op rendu contacts."""

    def _persist_contact_filter_now(self) -> None:
        """No-op persistance contacts."""

    def _refresh_contact_filter_list(self) -> None:
        """No-op rechargement contacts."""

    def _render_sms_filter_tree(self, reset_scroll: bool = False) -> None:
        """No-op rendu SMS."""

    def _persist_sms_filter_now(self) -> None:
        """No-op persistance SMS."""

    def _persist_chat_filter_now(self) -> None:
        """No-op persistance chats."""

    def _schedule_debounced_save(self, _attr: str, cb: object) -> None:
        """Exécute la sauvegarde différée immédiatement."""
        if callable(cb):
            cb()

    def _show_page(self, page_key: str) -> None:
        """Mémorise la page active."""
        self.active_page_key = page_key


class TestUiMixinsCoverage(unittest.TestCase):
    """Couvre les actions contacts, SMS, désanonymisation et cycle de vie."""

    def test_contact_sms_and_deanon_actions(self) -> None:
        """Vérifie le cycle tri-state, les SMS, la désanonymisation et le lifecycle."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            host = _UiMixinsHost(root)
            host._toggle_contact_row_by_id("0")
            self.assertEqual(host.contact_filter_items[0]["decision"], "keep")
            host.contacts_filter_tree.selection_set(("0",))
            host._toggle_selected_contact_filter()
            self.assertEqual(host.contact_filter_items[0]["decision"], "ignore")
            host._apply_contact_decision_batch("undecided")
            self.assertEqual(host.contact_filter_items[0]["decision"], "undecided")
            host._set_all_contacts_selected(True, exclusive=True)
            self.assertTrue(host.contact_filter_items[0]["selected"])
            host._select_all_visible_contacts()

            host._toggle_sms_row_by_id("0")
            self.assertFalse(host.sms_filter_items[0]["selected"])
            host._deselect_short_sms_numbers()
            self.assertFalse(host.sms_filter_items[1]["selected"])
            host._set_all_sms_numbers_selected(True)
            self.assertTrue(host.sms_filter_items[0]["selected"])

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
                host.deanon_tree.selection_set(("0",))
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
            with patch.object(host, "destroy"):
                host._on_close_requested()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
