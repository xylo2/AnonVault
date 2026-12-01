# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'étape 2 bis : export facultatif du carnet de contacts."""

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


class TestContactsExportStep2B(unittest.TestCase):
    """Vérifie le flux étape 2 -> 2 bis -> 3, les périmètres, formats et l'aide."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_step2b_")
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
            self.app._last_focus_refresh_ts = float("inf")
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
    def test_step2b_scopes_formats_and_help_popup(self) -> None:
        """Vérifie l'exclusion des contacts ignorés, les 3 périmètres, les formats et l'aide."""
        self.app.gate_new_name_var.set("Dossier_Step2B")
        self.app._confirm_gate_and_workspace()
        self.app.contact_filter_items = [
            {"display_name": "Alice Gardee", "alias": "Alice G.", "identifiers": ["alice@ex.fr", "0601020304"], "count": 4, "decision": "keep", "selected": True},
            {"display_name": "Bob ATrier", "alias": "Bob A.", "identifiers": ["bob@ex.fr"], "count": 1, "decision": "undecided", "selected": True},
            {"display_name": "Charlie Ignore", "alias": "Charlie I.", "identifiers": ["charlie@ex.fr"], "count": 0, "decision": "ignore", "selected": False},
        ]
        self.app._save_contact_filter_and_continue()
        self.assertEqual(self.app.active_page_key, "contacts_export")
        self.assertIn("2 contact(s) sélectionné(s)", self.app.contacts_export_summary_var.get())
        self.assertIn("1 contact(s) mis de côté exclu(s)", self.app.contacts_export_summary_var.get())

        keep_lbl = next(lbl for lbl, code in CleanContactsRosterExporter.SCOPE_OPTIONS if code == CleanContactsRosterExporter.SCOPE_KEEP_ONLY)
        self.app.contacts_export_scope_var.set(keep_lbl)
        self.app._refresh_contacts_export_summary()
        self.assertIn("1 contact(s) sélectionné(s)", self.app.contacts_export_summary_var.get())

        out_vcf: str = os.path.join(self.tmp_root, "export_keep.vcf")
        self.app.contacts_export_format_var.set(CleanContactsRosterExporter.FORMAT_VCARD)
        with patch("tkinter.filedialog.asksaveasfilename", return_value=out_vcf):
            self.app._export_clean_contacts_roster_ui()
        with open(out_vcf, "r", encoding="utf-8") as f_v:
            vcf_txt: str = f_v.read()
        self.assertIn("FN:Alice Gardee", vcf_txt)
        self.assertNotIn("Bob ATrier", vcf_txt)
        self.assertNotIn("Charlie Ignore", vcf_txt)

        undec_lbl = next(lbl for lbl, code in CleanContactsRosterExporter.SCOPE_OPTIONS if code == CleanContactsRosterExporter.SCOPE_UNDECIDED_ONLY)
        self.app.contacts_export_scope_var.set(undec_lbl)
        out_outlook: str = os.path.join(self.tmp_root, "export_undec.csv")
        self.app.contacts_export_format_var.set(CleanContactsRosterExporter.FORMAT_OUTLOOK_CSV)
        with patch("tkinter.filedialog.asksaveasfilename", return_value=out_outlook):
            self.app._export_clean_contacts_roster_ui()
        with open(out_outlook, "r", encoding="utf-8-sig") as f_o:
            out_txt: str = f_o.read()
        self.assertIn("Bob ATrier", out_txt)
        self.assertNotIn("Alice Gardee", out_txt)
        self.assertNotIn("Charlie Ignore", out_txt)

        with patch("tkinter.messagebox.showinfo") as mock_help:
            self.app._show_contacts_export_help_popup()
            mock_help.assert_called_once()
