# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires des filtres cumulatifs, domaines et menu contextuel (Étape 2)."""

import os
import shutil
import tempfile
import tkinter as tk
import unittest
from doc_anonymizer.gui_dropdown import CleanDropdown
import gui_anonymizer


class TestContactCumulativeFilters(unittest.TestCase):
    """Vérifie le cumul Statut x Regroupement, Sans domaine et le menu contextuel."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_cum_filt_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_root
        try:
            self.app = gui_anonymizer.AnonymizerGuiApp()
            self.app.withdraw()
            self.app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        if hasattr(self, "app") and self.app is not None:
            try:
                self.app.destroy()
            except tk.TclError:
                pass
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_cumulative_filters_no_domain_and_contextual_menu(self) -> None:
        """Valide le cumul Gardés + Fusionnés, Sans domaine et le menu contextuel."""
        self.app.gate_new_name_var.set("Dossier_Filtres_Cumulatifs")
        self.app._confirm_gate_and_workspace()
        self.app._show_page("setup")

        self.app.contact_filter_items = [
            {
                "display_name": "Alice Fusionnee",
                "alias": "Alice F.",
                "identifiers": ["alice@exemple.invalid", "06 00 00 00 01"],
                "source_origin": "Carnet",
                "is_discovered": False,
                "is_merged": True,
                "count": 3,
                "decision": "keep",
                "selected": True,
            },
            {
                "display_name": "Bob Simple",
                "alias": "Bob S.",
                "identifiers": ["06 00 00 00 02"],
                "source_origin": "SMS découvert",
                "is_discovered": True,
                "is_merged": False,
                "count": 2,
                "decision": "keep",
                "selected": True,
            },
            {
                "display_name": "Claire A Trier",
                "alias": "Claire A.",
                "identifiers": ["claire@exemple.invalid"],
                "source_origin": "Carnet",
                "is_discovered": False,
                "is_merged": False,
                "count": 1,
                "decision": "undecided",
                "selected": True,
            },
        ]
        self.app._render_contact_filter_tree()
        self.assertEqual(len(self.app.contacts_filter_tree.get_children()), 3)

        self.app.contact_filter_view_var.set("Gardés")
        self.app.contact_group_var.set("Fusionnés")
        self.app._on_contact_view_changed()
        self.assertEqual(list(self.app.contacts_filter_tree.get_children()), ["0"])

        self.app.contact_filter_view_var.set("Tous")
        self.app.contact_group_var.set("Tous types")
        self.app.contact_domain_var.set("Sans domaine (1)")
        self.app._on_contact_view_changed()
        self.assertEqual(list(self.app.contacts_filter_tree.get_children()), ["1"])

        menu_single_simple = [e[0] for e in self.app._build_contact_context_menu(("1",)) if e]
        self.assertTrue(any("Renommer" in lbl for lbl in menu_single_simple))
        self.assertFalse(any("Fusionner" in lbl for lbl in menu_single_simple))
        self.assertFalse(any("Défusionner" in lbl for lbl in menu_single_simple))

        menu_multi_grouped = [e[0] for e in self.app._build_contact_context_menu(("0", "1")) if e]
        self.assertFalse(any("Renommer" in lbl for lbl in menu_multi_grouped))
        self.assertTrue(any("Fusionner" in lbl for lbl in menu_multi_grouped))
        self.assertTrue(any("Défusionner" in lbl for lbl in menu_multi_grouped))

        dd_var = tk.StringVar(value="Opt 1")
        dd = CleanDropdown(self.app, dd_var, [f"Opt {i}" for i in range(15)])
        dd._open_menu()
        dd._close_menu()


if __name__ == "__main__":
    unittest.main()
