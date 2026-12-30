# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de fusion, défusion et filtrage rapide des contacts regroupés."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestContactMergeAndSplit(unittest.TestCase):
    """Vérifie la fusion/défusion de contacts, l'onglet Fusionnés et contacts.txt."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_merge_split_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        try:
            self.app = acquire_shared_gui_app(self.tmp_root, sync_tasks=True)
        except tk.TclError as exc:
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_split_homonyms_filter_grouped_and_merge_contacts(self) -> None:
        """Vérifie le filtre Fusionnés, la défusion d'homonymes et la fusion manuelle."""
        self.app.gate_new_name_var.set("Dossier_Fusion_Defusion")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        csv_p: str = os.path.join(self.tmp_root, "contacts_import.csv")
        with open(csv_p, "w", encoding="utf-8") as f_c:
            f_c.write(
                "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value\n"
                "Camille,,camille.a@gmail.com ::: camille.b@orange.fr,\n"
                "Marc,Lefevre,marc.lefevre@exemple.fr,\n"
                "M. Lefevre,,06 11 22 33 44,\n"
            )
        self.app.controller.import_contacts_csv(ini_p, csv_p)
        self.app._show_page("setup")
        self.app.contact_group_var.set("Fusionnés")
        self.app._on_contact_view_changed()
        grouped_rows = self.app.contacts_filter_tree.get_children()
        self.assertEqual(len(grouped_rows), 1)
        row_vals = tuple(
            self.app.contacts_filter_tree.item(next(iter(grouped_rows)), "values")
        )
        self.assertIn("⇄ Camille", row_vals[1])

        self.app.contacts_filter_tree.selection_set(grouped_rows)
        self.app._split_selected_contact_ui()

        self.app.contact_group_var.set("Tous types")
        self.app._on_contact_view_changed()
        names_after_split = {it["display_name"] for it in self.app.contact_filter_items}
        self.assertIn("Camille (gmail.com)", names_after_split)
        self.assertIn("Camille (orange.fr)", names_after_split)

        with open(paths["contacts_file"], "r", encoding="utf-8") as f_ct:
            ct_txt: str = f_ct.read()
        self.assertIn("camille.a@gmail.com = Camille-1", ct_txt)
        self.assertIn("camille.b@orange.fr = Camille-2", ct_txt)

        marc_indices = [
            str(idx)
            for idx, it in enumerate(self.app.contact_filter_items)
            if "Lefevre" in str(it.get("display_name") or "")
        ]
        self.assertEqual(len(marc_indices), 2)
        self.app.contacts_filter_tree.selection_set(marc_indices)
        with patch("tkinter.simpledialog.askstring", return_value="Marc Lefevre"):
            self.app._merge_selected_contacts_ui()

        self.app.contact_group_var.set("Fusionnés")
        self.app._on_contact_view_changed()
        self.assertEqual(len(self.app.contacts_filter_tree.get_children()), 1)


if __name__ == "__main__":
    unittest.main()
