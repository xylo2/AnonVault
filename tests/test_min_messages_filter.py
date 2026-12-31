# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests du filtre par nombre minimum de messages sur Contacts, SMS et Chats."""

import json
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


class TestMinMessagesFilter(unittest.TestCase):
    """Vérifie le filtre par nombre minimum de messages sur Contacts, SMS et Chats."""

    def setUp(self) -> None:
        """Prépare un dossier de travail et initialise l'application partagée."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_min_msgs_")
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
        self.ini_p: str = self.app.controller.create_workspace("Dossier_Filtre_Messages")
        self.app._refresh_workspaces(select_ini=self.ini_p)
        self.paths = self.app.controller.resolve_workspace_paths(self.ini_p)

    def tearDown(self) -> None:
        """Libère l'application partagée et nettoie le répertoire temporaire."""
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_contacts_min_messages_filter_and_persists_selection(self) -> None:
        """Vérifie le seuil minimum de messages sur les contacts et sa sauvegarde disque."""
        audits_dir: str = os.path.join(self.paths["workspace_root"], "audits")
        os.makedirs(audits_dir, exist_ok=True)
        with open(os.path.join(audits_dir, ".sms_numbers_cache.json"), "w", encoding="utf-8") as f_sc:
            json.dump({"signature": [], "stats": {"0600000002": {"count": 7}}}, f_sc)
        with open(os.path.join(audits_dir, ".chats_filter_cache.json"), "w", encoding="utf-8") as f_cc:
            json.dump({"signature": [], "metas": [{"participants": ["Contact_Test_3"], "count": 14}]}, f_cc)
        with open(self.paths["mapping_file"], "w", encoding="utf-8") as f_m:
            json.dump(
                {
                    "Contact_Test_1": {"alias": "Contact T.", "real_name": "Contact_Test_1"},
                    "0600000002": {"alias": "Contact T-2", "real_name": "Contact_Test_2"},
                    "Contact_Test_3": {"alias": "Contact T-3", "real_name": "Contact_Test_3"},
                },
                f_m,
            )
        self.app._refresh_contact_filter_list()
        self.app._set_all_contacts_selected(False)
        self.app.contact_min_msg_var.set("≥ 5 msgs")
        self.app._on_contact_view_changed()
        self.assertEqual(len(self.app.contacts_filter_tree.get_children()), 2)
        self.app._set_all_contacts_selected(True)
        dec_path = os.path.join(self.paths["contacts_dir"], "contacts_decisions.json")
        with open(dec_path, "r", encoding="utf-8") as f_dec:
            saved = json.load(f_dec)
        self.assertEqual(saved["contact_test_1"], "ignore")
        self.assertEqual(saved["contact_test_2"], "keep")
        self.assertEqual(saved["contact_test_3"], "keep")
    def test_sms_min_messages_filter_and_persists_selection(self) -> None:
        """Vérifie le seuil minimum de messages sur les numéros SMS et sa sauvegarde disque."""
        self.app.sms_filter_items = [
            {
                "phone": "0600000001",
                "display_name": "Contact_Test_1",
                "count": 1,
                "is_short": False,
                "selected": False,
            },
            {
                "phone": "0600000002",
                "display_name": "Contact_Test_2",
                "count": 5,
                "is_short": False,
                "selected": False,
            },
            {
                "phone": "0600000003",
                "display_name": "Contact_Test_3",
                "count": 12,
                "is_short": False,
                "selected": False,
            },
        ]
        self.app.sms_min_msg_var.set("≥ 5 msgs")
        self.app._on_sms_view_changed()
        self.assertEqual(len(self.app.sms_filter_tree.get_children()), 2)
        self.app._set_all_sms_numbers_selected(True)
        self.app._persist_sms_filter_now()
        wl_path = os.path.join(self.paths["contacts_dir"], "whitelist_contacts.json")
        with open(wl_path, "r", encoding="utf-8") as f_wl:
            saved_wl = json.load(f_wl)
        self.assertEqual(saved_wl, ["0600000002", "0600000003"])

    def test_chat_min_messages_filter_and_persists_selection(self) -> None:
        """Vérifie le seuil minimum de messages sur les messageries et sa sauvegarde disque."""
        self.app.chat_filter_items = [
            {
                "platform": "WhatsApp",
                "conversation": "Conv_A",
                "participants": ["Utilisateur_A"],
                "participants_display": "Utilisateur_A",
                "count": 2,
                "selected": False,
            },
            {
                "platform": "Signal",
                "conversation": "Conv_B",
                "participants": ["Contact_Test_1"],
                "participants_display": "Contact_Test_1",
                "count": 15,
                "selected": False,
            },
        ]
        self.app.chat_min_msg_var.set("≥ 10 msgs")
        self.app._on_chat_view_changed()
        self.assertEqual(len(self.app.chat_filter_tree.get_children()), 1)
        self.app._set_all_chats_selected(True)
        self.app._persist_chat_filter_now()
        wl_chats_path = os.path.join(self.paths["contacts_dir"], "whitelist_chats.json")
        with open(wl_chats_path, "r", encoding="utf-8") as f_chat:
            saved_chats = json.load(f_chat)
        self.assertEqual(saved_chats, ["Conv_B"])

if __name__ == "__main__":
    unittest.main()
