# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le filtrage et la sélection des contacts à l'Étape 2."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestDiscoveredContactsUnified(unittest.TestCase):
    """Vérifie le chargement, le filtre et les actions par lot dans l'Étape 2."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_disc_unified_")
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
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            self.app = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_discovered_sources_filter_rename_and_reanonymize_prompt(self) -> None:
        """Vérifie l'affichage des 3 contacts et le tri par lot à l'Étape 2."""
        self.app.gate_new_name_var.set("Dossier_Contacts_Decouverts")
        self.app._confirm_gate_and_workspace()
        self.app._set_workflow_mode("lawyer", navigate=False)
        ini_p: str = self.app.current_ini_var.get()
        csv_p: str = os.path.join(self.tmp_root, "trois_contacts.csv")
        with open(csv_p, "w", encoding="utf-8") as f_csv:
            f_csv.write(
                "First Name,Last Name,E-mail 1 - Value\n"
                "Claire,Bernard,claire.bernard@exemple.fr\n"
                "Thomas,Moreau,thomas.moreau@exemple.fr\n"
                "Paul,Vasseur,paul.vasseur@exemple.fr\n"
            )
        self.app.controller.import_contacts_csv(ini_p, csv_p)
        self.app._refresh_contact_filter_list()
        self.app._show_page("setup")
        self.assertEqual(len(self.app.contacts_filter_tree.get_children()), 3)
        self.app._apply_contact_decision_batch("keep")
        self.assertTrue(
            all(it["decision"] == "keep" for it in self.app.contact_filter_items)
        )
