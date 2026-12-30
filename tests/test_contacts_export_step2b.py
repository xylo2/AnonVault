# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de l'étape 7 bis : export facultatif du carnet nettoyé en fin de parcours."""

import csv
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
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_step2b_")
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

    def test_end_of_workflow_export_scopes_sources_rich_fields_and_help(self) -> None:
        """Vérifie Étape 2 -> 3, filtres statut/source, BDAY/ADR/NOTES et popup d'aide."""
        self.app.gate_new_name_var.set("Dossier_Step7B")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        src_csv: str = os.path.join(paths["input_contacts_dir"], "carnet_initial.csv")
        with open(src_csv, "w", encoding="utf-8-sig", newline="") as f_c:
            f_c.write(
                "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value,Birthday,Address 1 - Formatted,Notes\n"
                'Alice,Gardee,alice@ex.fr,0601020304,1988-04-12,"10 rue Victor Hugo, Caen",Note carnet Alice\n'
            )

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
        self.app._save_contact_filter_and_continue()
        self.assertEqual(self.app.active_page_key, "sms")

        self.app._show_page("contacts_export")
        self.assertIn(
            "2 contact(s) sélectionné(s)", self.app.contacts_export_summary_var.get()
        )
        self.assertIn(
            "1 contact(s) mis de côté exclu(s)",
            self.app.contacts_export_summary_var.get(),
        )

        cat_only_lbl = next(
            lbl
            for lbl, code in CleanContactsRosterExporter.SOURCE_OPTIONS
            if code == CleanContactsRosterExporter.SOURCE_CATALOG_ONLY
        )
        self.app.contacts_export_source_var.set(cat_only_lbl)
        self.app._refresh_contacts_export_summary()
        self.assertIn(
            "1 contact(s) sélectionné(s)", self.app.contacts_export_summary_var.get()
        )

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
            call_args = mock_help.call_args[0]
            self.assertIn("https://", call_args[1])
            self.assertIn("Importer", call_args[1])
