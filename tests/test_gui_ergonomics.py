# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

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


class TestGuiErgonomics(unittest.TestCase):
    """Vérifie navigation, bouton Paramètres, liens externes, progression et audit."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_gui_ergo_")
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
    def test_navigation_settings_button_links_tree_and_audit(self) -> None:
        """Regroupe la vérification du bouton Paramètres, des liens, des tuiles et de l'audit."""
        self.app._show_page("gate")
        self.app.update_idletasks()
        self.assertEqual(self.app.btn_workspace_settings.winfo_manager(), "")

        self.app.gate_new_name_var.set("Dossier_Test_2026")
        self.app._confirm_gate_and_workspace()
        self.assertEqual(self.app.active_page_key, "documents")
        self.app.update_idletasks()
        self.assertEqual(self.app.btn_workspace_settings.winfo_manager(), "pack")

        ini_p: str = self.app.current_ini_var.get()
        ext_folder: str = os.path.join(self.tmp_root, "Dossier_Sante_Test")
        os.makedirs(ext_folder, exist_ok=True)
        with open(os.path.join(ext_folder, "note.txt"), "w", encoding="utf-8") as f_n:
            f_n.write("Contenu test\n")
        self.app.controller.register_or_copy_sources(ini_p, [ext_folder], copy_external=False)
        self.app._refresh_workspace_counters()
        rows = self.app.links_tree.get_children()
        self.assertEqual(len(rows), 1)
        status_v, _, name_v, path_v = tuple(self.app.links_tree.item(next(iter(rows)), "values"))
        self.assertEqual((status_v, name_v, path_v), ("✓ Actif", "Dossier_Sante_Test", os.path.normpath(ext_folder)))
        self.app.links_tree.selection_set(next(iter(rows)))
        self.app._remove_selected_linked_source()
        self.assertEqual(len(self.app.links_tree.get_children()), 0)

        for page_key in ("setup", "sms", "chats", "mode", "run", "export"):
            self.app._show_page(page_key)
            self.assertEqual(self.app.active_page_key, page_key)

        self.app._append_log("[2/4] Extrait : piece_test.pdf")
        self.assertIn("50 % (2/4)", self.app.run_progress_label_var.get())

        paths = self.app.controller.resolve_workspace_paths(ini_p)
        os.makedirs(paths["results_dir"], exist_ok=True)
        with open(os.path.join(paths["results_dir"], ".anonymization_state.json"), "w", encoding="utf-8") as f_st:
            json.dump(
                {
                    "compteur_paires": {"Utilisateur_A": 7, "Contact_Test_1": 2},
                    "stats_anonymisation": {
                        "documents_traites": 12,
                        "noms_masques": 34,
                        "coordonnees_masquees": 9,
                        "identifiants_masques": 3,
                        "lieux_dates_masques": 15,
                    },
                },
                f_st,
            )
        self.app._refresh_dashboard_cards()
        self.assertEqual(self.app.stat_vars["docs"].get(), "12")
        self.assertEqual(self.app.stat_vars["names"].get(), "34")

        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_aud:
            f_aud.write("Utilisateur_A = Utilisateur A.\nContact_Test_1 = Contact T.\n")
        self.app._show_page("audit")
        children = self.app.audit_tree.get_children()
        self.assertEqual(len(children), 2)
        self.assertEqual(self.app.audit_tree.item(next(iter(children)), "values"), ("7x", "Utilisateur_A", "Utilisateur A."))
        self.app._exclude_selected_audit()
        self.assertEqual(len(self.app.audit_tree.get_children()), 1)


if __name__ == "__main__":
    unittest.main()
