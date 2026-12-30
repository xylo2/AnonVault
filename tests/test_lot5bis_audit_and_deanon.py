# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier du Lot 5 bis : filtres d'audit (Étape 7) et correspondance unique (Étape 9)."""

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

from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app

class TestLot5BisAuditAndDeanon(unittest.TestCase):
    """Valide la barre de filtres de l'Étape 7 et la correspondance unique de l'Étape 9."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_lot5bis_")
        try:
            self.app = acquire_shared_gui_app(self.tmp_root, sync_tasks=True)
        except tk.TclError as exc:
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_step7_segmented_filters_and_decision_revision(self) -> None:
        """Vérifie les onglets À vérifier / Masqués / Ignorés / Tous et la bascule."""
        self.app.gate_new_name_var.set("Dossier_Lot5Bis_Audit")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)
        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_aud:
            f_aud.write("Claire Moreau = Claire M.\nObjetInutile = O.\n")
        self.app._show_page("audit")
        self.assertEqual(len(self.app.audit_tree.get_children()), 2)
        self.app._approve_selected_audit()
        self.assertEqual(len(self.app.audit_tree.get_children()), 1)
        self.app.audit_filter_view_var.set("masked")
        self.app._on_audit_view_changed()
        masked_rows = self.app.audit_tree.get_children()
        self.assertEqual(len(masked_rows), 1)
        self.app.audit_tree.selection_set(next(iter(masked_rows)))
        self.app._exclude_selected_audit()
        with open(paths["manual_contacts_file"], "r", encoding="utf-8") as f_man:
            self.assertNotIn("Claire Moreau", f_man.read())
        with open(paths["excluded_words_file"], "r", encoding="utf-8") as f_ex:
            self.assertIn("claire", f_ex.read().lower())
    def test_step9_unique_match_auto_selected_and_dropdown_hidden(self) -> None:
        """Vérifie la sélection automatique unique sans homonymes à l'Étape 9."""
        self.app.gate_new_name_var.set("Dossier_Lot5Bis_Deanon")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)
        with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
            json.dump(
                {
                    "Hélène Laurent": {
                        "alias": "Hélène L.",
                        "real_name": "Hélène Laurent",
                    },
                    "Marc Lefevre": {
                        "alias": "Marc L.",
                        "real_name": "Marc Lefevre",
                    },
                    "Marc Lemaire": {
                        "alias": "Marc L.",
                        "real_name": "Marc Lemaire",
                    },
                },
                f_m,
            )
        ai_doc: str = os.path.join(self.tmp_root, "retour_ia.md")
        with open(ai_doc, "w", encoding="utf-8") as f_ai:
            f_ai.write("Entretien avec Hélène L. et Marc L. au cabinet.\n")
        self.app._show_page("deanon")
        self.app.deanon_files = [ai_doc]
        self.app._run_deanon_analysis()
        by_tok = {p["token"]: p for p in self.app.deanon_proposals}
        self.assertEqual(by_tok["Hélène L."]["proposed"], "Hélène Laurent")
        self.assertEqual(by_tok["Hélène L."]["alternatives"], list())
        self.assertIn("Correspondance unique", by_tok["Hélène L."]["status"])
        self.assertIn("Ambigu", by_tok["Marc L."]["status"])
        for idx, prop in enumerate(self.app.deanon_proposals):
            if prop["token"] == "Hélène L.":
                self.app.deanon_tree.selection_set(str(idx))
                self.app._on_deanon_row_selected()
                self.assertEqual(self.app.combo_deanon_alts.winfo_manager(), "")
            elif prop["token"] == "Marc L.":
                self.app.deanon_tree.selection_set(str(idx))
                self.app._on_deanon_row_selected()
                self.assertEqual(self.app.combo_deanon_alts.winfo_manager(), "pack")

if __name__ == "__main__":
    unittest.main()
