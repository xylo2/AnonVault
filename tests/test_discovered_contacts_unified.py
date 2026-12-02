# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'intégration des contacts découverts dans l'étape 2."""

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

import gui_anonymizer


class TestDiscoveredContactsUnified(unittest.TestCase):
    """Vérifie le tableau unifié des contacts découverts, leur revue et ré-anonymisation."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_disc_contacts_")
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
    def test_discovered_sources_filter_rename_and_reanonymize_prompt(self) -> None:
        """Valide badges Source, filtre Découverts, renommage et bouton Étape 6."""
        self.app.gate_new_name_var.set("Dossier_Contacts_Decouverts")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        csv_p: str = os.path.join(paths["input_contacts_dir"], "carnet.csv")
        with open(csv_p, "w", encoding="utf-8") as f_c:
            f_c.write("First Name,Last Name,E-mail 1 - Value\nAlice,Martin,alice@ex.fr\n")
        c_dir: str = paths["contacts_dir"]
        with open(os.path.join(c_dir, "discovered_email_contacts.txt"), "w", encoding="utf-8") as f_e:
            f_e.write("bob@domaine.fr = Contact_Mail_001\n")
        with open(os.path.join(c_dir, "discovered_chat_contacts.txt"), "w", encoding="utf-8") as f_ch:
            f_ch.write("Claire Bernard = Claire B.\n")
        with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
            f_m.write("Marc Valmont = Marc V.\n")

        self.assertEqual(self.app.controller.count_discovered_contacts(ini_p), 3)
        self.app._refresh_dashboard_cards()
        self.assertIn("3 contacts découverts", self.app.btn_review_discovered.cget("text"))

        self.app._open_discovered_contacts_review()
        self.assertEqual(self.app.active_page_key, "setup")
        self.assertEqual(self.app.contact_filter_view_var.get(), "Découverts")
        self.assertEqual(len(self.app.contacts_filter_tree.get_children()), 3)

        sources_seen = {
            self.app.contacts_filter_tree.item(iid, "values")[2]
            for iid in self.app.contacts_filter_tree.get_children()
        }
        self.assertEqual(sources_seen, {"E-mail découvert", "Chat découvert", "Audit"})

        first_iid: str = next(iter(self.app.contacts_filter_tree.get_children()))
        self.app.contacts_filter_tree.selection_set((first_iid,))
        with patch("tkinter.simpledialog.askstring", return_value="Claire Bernard Renommee"):
            self.app._rename_selected_contact_ui()
        names_now = {it["display_name"] for it in self.app.contact_filter_items}
        self.assertIn("Claire Bernard Renommee", names_now)

        os.makedirs(os.path.join(paths["results_dir"], "batch_01"), exist_ok=True)
        self.app._reviewing_discovered_contacts = True
        with patch("tkinter.messagebox.askyesno", return_value=True), patch.object(
            self.app, "_start_job"
        ) as mock_job:
            self.app._save_contact_filter_and_continue()
            mock_job.assert_called_once_with("reset_anonymize_only")
    def test_late_sms_and_chat_addition_surfaces_new_contacts_at_step2(self) -> None:
        """Vérifie la remontée en 'À trier' des correspondants SMS/chats ajoutés tardivement."""
        self.app.gate_new_name_var.set("Dossier_SMS_Chats_Tardifs")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        csv_p: str = os.path.join(paths["input_contacts_dir"], "initial.csv")
        with open(csv_p, "w", encoding="utf-8") as f_c:
            f_c.write("First Name,Last Name,Phone 1 - Value\nAlice,Martin,0600000001\n")

        self.app._advance_from_documents()
        self.assertEqual(self.app.active_page_key, "setup")
        self.assertEqual(len(self.app.contact_filter_items), 1)
        self.app._apply_contact_decision_batch("keep")

        sms_p: str = os.path.join(paths["sources_dir"], "sms_tardif.xml")
        with open(sms_p, "w", encoding="utf-8") as f_s:
            f_s.write(
                '<smses count="2">'
                '<sms address="0600000001" contact_name="Alice Martin" body="Déjà connue" />'
                '<sms address="0600000002" contact_name="Sophie Laurent" body="Nouveau SMS" />'
                "</smses>"
            )
        wa_p: str = os.path.join(paths["sources_dir"], "whatsapp_tardif.txt")
        with open(wa_p, "w", encoding="utf-8") as f_w:
            f_w.write("12/06/2026, 10:00 - Marc Dupuis: Nouveau message chat\n")

        self.app._advance_from_documents()
        self.app._show_page("setup")

        by_name = {it["display_name"]: it for it in self.app.contact_filter_items}
        self.assertEqual(by_name["Alice Martin"]["decision"], "keep")
        self.assertIn("Sophie Laurent", by_name)
        self.assertEqual(by_name["Sophie Laurent"]["decision"], "undecided")
        self.assertEqual(by_name["Sophie Laurent"]["source_origin"], "SMS découvert")
        self.assertIn("Marc Dupuis", by_name)
        self.assertEqual(by_name["Marc Dupuis"]["decision"], "undecided")
        self.assertEqual(by_name["Marc Dupuis"]["source_origin"], "Chat découvert")


if __name__ == "__main__":
    unittest.main()
