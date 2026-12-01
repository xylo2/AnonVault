# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de sélection multiple, glisser clavier Espace+Flèches, double-clic et menus."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
import gui_anonymizer


class TestMultiRowSelectionActions(unittest.TestCase):
    """Vérifie le clic, Espace+Clic+Flèches, le double-clic et le menu contextuel."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_multi_sel_")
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
    def test_space_click_and_arrows_extends_range_without_toggling(self) -> None:
        """Vérifie qu'Espace + Clic + Flèches étend puis réduit la sélection et synchronise ☐/☑."""
        self.app.gate_new_name_var.set("Dossier_Space_Arrows")
        self.app._confirm_gate_and_workspace()
        self.app._show_page("setup")
        self.app.contact_filter_items = [
            {"display_name": f"Contact {i}", "alias": f"Contact {i}.", "identifiers": [], "count": 1, "decision": "undecided", "selected": True}
            for i in range(4)
        ]
        self.app._render_contact_filter_tree()
        self.app.update_idletasks()
        tree = self.app.contacts_filter_tree
        tree.selection_set(("0",))
        tree.focus("0")

        state = getattr(tree, "_space_drag_state")
        state["on_space_press"]()
        with patch.object(tree, "identify_region", return_value="cell"), patch.object(tree, "identify_row", return_value="1"), patch.object(tree, "identify_column", return_value="#2"):
            tree.tk.call("event", "generate", tree._w, "<ButtonPress-1>", "-x", 50, "-y", 50)
        self.assertEqual(tuple(tree.selection()), ("1",))

        for target_row, expected in (("2", ("1", "2")), ("3", ("1", "2", "3")), ("2", ("1", "2"))):
            tree.focus(target_row)
            state["apply_range"]()
            self.assertEqual(tuple(tree.selection()), expected)

        self.assertEqual(tree.item("1", "text"), "☑")
        self.assertEqual(tree.item("0", "text"), "☐")
        self.assertEqual(state["on_space_release"](), "break")
        self.assertEqual([it["decision"] for it in self.app.contact_filter_items], ["undecided"] * 4)

        hdr_cmd = tree.heading("#0", "command")
        if hdr_cmd:
            tree.tk.call(hdr_cmd)
            self.assertEqual(len(tree.selection()), 4)
            tree.tk.call(hdr_cmd)
            self.assertEqual(len(tree.selection()), 0)
        with patch.object(tree, "identify_region", return_value="cell"), patch.object(tree, "identify_column", return_value="#0"), patch.object(tree, "identify_row", return_value="2"):
            tree.tk.call("event", "generate", tree._w, "<ButtonPress-1>", "-x", 10, "-y", 50)
    def test_multi_row_batch_actions_across_tables(self) -> None:
        """Valide Ctrl+A, menu contextuel et actions par lot sur liens, doublons, SMS, chats et audit."""
        self.app.gate_new_name_var.set("Dossier_Multi_Select")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        ext_dir: str = os.path.join(self.tmp_root, "ext_sources")
        os.makedirs(ext_dir, exist_ok=True)
        files_ext: list[str] = [os.path.join(ext_dir, f"piece_{idx}.txt") for idx in (1, 2, 3)]
        for idx, fp in enumerate(files_ext, start=1):
            with open(fp, "w", encoding="utf-8") as f_out:
                f_out.write(f"Contenu {idx}\n")

        self.app.controller.register_or_copy_sources(ini_p, files_ext, copy_external=False)
        self.app._refresh_workspace_counters()
        self.assertEqual(len(self.app.links_tree.get_children()), 3)
        self.app._select_all_linked_sources()
        self.app._remove_selected_linked_source()
        self.assertEqual(len(self.app.links_tree.get_children()), 0)

        self.app.duplicate_filter_items = [
            {"group_id": "Groupe 01", "filename": "a.txt", "size_display": "1 Ko", "path": "/tmp/a.txt", "selected": True},
            {"group_id": "Groupe 01", "filename": "b.txt", "size_display": "1 Ko", "path": "/tmp/b.txt", "selected": True},
        ]
        self.app._render_duplicate_filter_tree()
        self.app._select_all_duplicates()
        self.app._toggle_selected_duplicate_filter()
        self.assertEqual([it["selected"] for it in self.app.duplicate_filter_items], [False, False])

        self.app.sms_filter_items = [
            {"phone": "0600000001", "display_name": "Contact 1", "count": 5, "is_short": False, "selected": False},
            {"phone": "0600000002", "display_name": "Contact 2", "count": 3, "is_short": False, "selected": False},
        ]
        self.app._render_sms_filter_tree()
        self.app.sms_filter_tree.selection_set(["0", "1"])
        self.app._toggle_selected_sms_filter()
        self.assertEqual([it["selected"] for it in self.app.sms_filter_items], [True, True])

        self.app.chat_filter_items = [
            {"platform": "WhatsApp", "conversation": "C1", "participants": [], "count": 4, "selected": True},
            {"platform": "Signal", "conversation": "C2", "participants": [], "count": 2, "selected": True},
        ]
        self.app._render_chat_filter_tree()
        self.app.chat_filter_tree.selection_set(["0", "1"])
        self.app._set_all_chats_selected(False)
        self.assertEqual([it["selected"] for it in self.app.chat_filter_items], [False, False])

        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_au:
            f_au.write("Nom Un = Nom U.\nNom Deux = Nom D.\n")
        self.app._refresh_audit_list()
        self.app._select_all_audit_rows()
        self.app._exclude_selected_audit()
        self.assertEqual(len(self.app.audit_tree.get_children()), 0)

        tree_c = self.app.contacts_filter_tree
        with patch.object(tree_c, "identify_region", return_value="cell"), patch.object(tree_c, "identify_row", return_value="0"), patch.object(tree_c, "identify_column", return_value="#2"), patch.object(tk.Menu, "tk_popup"):
            tree_c.tk.call("event", "generate", tree_c._w, "<Button-3>", "-x", 40, "-y", 40)
            tree_c.tk.call("event", "generate", tree_c._w, "<Button-1>", "-x", 40, "-y", 40)
            tree_c.tk.call("event", "generate", tree_c._w, "<Button-1>", "-x", 40, "-y", 40)
