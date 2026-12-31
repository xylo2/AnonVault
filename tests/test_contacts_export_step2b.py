# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de l'étape 7 bis : export facultatif du carnet nettoyé en fin de parcours."""

import csv
import json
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

from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app

class TestContactsExportStep2B(unittest.TestCase):
    """Vérifie le parcours Étape 2 -> 3, l'export après Étape 7, les filtres et les métadonnées."""

    def setUp(self) -> None:
        """Prépare un dossier de travail et des contacts de test."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_step2b_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            self.app = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")
        self.app.gate_new_name_var.set("Dossier_Step7B")
        self.app._confirm_gate_and_workspace()
        self.paths = self.app.controller.resolve_workspace_paths(self.app.current_ini_var.get())
        src_csv: str = os.path.join(self.paths["input_contacts_dir"], "carnet_initial.csv")
        with open(src_csv, "w", encoding="utf-8-sig", newline="") as f_c:
            f_c.write(
                "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value,Birthday,Address 1 - Formatted,Notes\n"
                'Alice,Gardee,alice@ex.fr,0601020304,1988-04-12,"10 rue Victor Hugo, Caen",Note carnet Alice\n'
            )
        self.app.controller.load_contact_filter_items(self.app.current_ini_var.get())
        self.app.contact_filter_items = [
            {
                "display_name": "Alice Gardee",
                "alias": "Alice G.",
                "identifiers": ["alice@ex.fr", "0601020304"],
                "source_origin": "Carnet",
                "is_discovered": False,
                "count": 4,
                "decision": "keep",
                "selected": True,
            },
            {
                "display_name": "Bob Decouvert",
                "alias": "Bob D.",
                "identifiers": ["bob@ex.fr"],
                "source_origin": "E-mail découvert",
                "is_discovered": True,
                "count": 1,
                "decision": "undecided",
                "selected": True,
            },
            {
                "display_name": "Charlie Ignore",
                "alias": "Charlie I.",
                "identifiers": ["charlie@ex.fr"],
                "source_origin": "Carnet",
                "is_discovered": False,
                "count": 0,
                "decision": "ignore",
                "selected": False,
            },
        ]

    def tearDown(self) -> None:
        """Libère l'application partagée et supprime le dossier temporaire."""
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_save_contact_filter_persists_decisions_and_advances_to_sms(self) -> None:
        """Vérifie la sauvegarde disque des décisions de l'Étape 2 et le passage à l'Étape 3."""
        self.app._save_contact_filter_and_continue()
        self.assertEqual(self.app.active_page_key, "sms")
        dec_path = os.path.join(self.paths["contacts_dir"], "contacts_decisions.json")
        with open(dec_path, "r", encoding="utf-8") as f_dec:
            decisions = json.load(f_dec)
        self.assertEqual(decisions["alice gardee"], "keep")
        self.assertEqual(decisions["charlie ignore"], "ignore")

    def test_export_catalog_only_google_csv_preserves_rich_fields(self) -> None:
        """Vérifie l'export CSV Google Contacts avec filtrage sur les carnets initiaux."""
        self.app._show_page("contacts_export")
        cat_only_lbl = next(
            lbl
            for lbl, code in CleanContactsRosterExporter.SOURCE_OPTIONS
            if code == CleanContactsRosterExporter.SOURCE_CATALOG_ONLY
        )
        self.app.contacts_export_source_var.set(cat_only_lbl)
        out_google: str = os.path.join(self.tmp_root, "export_rich.csv")
        self.app.contacts_export_format_var.set(
            CleanContactsRosterExporter.FORMAT_GOOGLE_CSV
        )
        with patch("tkinter.filedialog.asksaveasfilename", return_value=out_google):
            self.app._export_clean_contacts_roster_ui()
        with open(out_google, "r", encoding="utf-8-sig") as f_g:
            rows = list(csv.DictReader(f_g))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Name"], "Alice Gardee")
        self.assertEqual(rows[0]["Birthday"], "1988-04-12")
        self.assertEqual(rows[0]["Address 1 - Formatted"], "10 rue Victor Hugo, Caen")
        self.assertEqual(rows[0]["Notes"], "Note carnet Alice")

    def test_export_discovered_only_vcard_and_help_popup(self) -> None:
        """Vérifie l'export vCard des contacts découverts et l'aide contextuelle."""
        self.app._show_page("contacts_export")
        disc_only_lbl = next(
            lbl
            for lbl, code in CleanContactsRosterExporter.SOURCE_OPTIONS
            if code == CleanContactsRosterExporter.SOURCE_DISCOVERED_ONLY
        )
        self.app.contacts_export_source_var.set(disc_only_lbl)
        out_vcf: str = os.path.join(self.tmp_root, "export_disc.vcf")
        self.app.contacts_export_format_var.set(
            CleanContactsRosterExporter.FORMAT_VCARD
        )
        with patch("tkinter.filedialog.asksaveasfilename", return_value=out_vcf):
            self.app._export_clean_contacts_roster_ui()
        with open(out_vcf, "r", encoding="utf-8") as f_v:
            vcf_txt: str = f_v.read()
        self.assertIn("FN:Bob Decouvert", vcf_txt)
        self.assertNotIn("Alice Gardee", vcf_txt)
        with patch("tkinter.messagebox.showinfo") as mock_help:
            self.app._show_contacts_export_help_popup()
            self.assertIn("https://", mock_help.call_args[0][1])
