# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests fonctionnels sur les workflows GUI (audit, export, chats, SMS, runner) et homonymes."""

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

from doc_anonymizer.contact_merger import ContactCatalogMerger
import gui_anonymizer


class TestGuiMixinsWorkflowsCoverage(unittest.TestCase):
    """Couvre les actions utilisateur sur les tableaux, le journal d'exécution et la désanonymisation."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_gui_wf_cov_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        with open(os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8") as f_p:
            f_p.write("camille\nmarc\nsophie\n")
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

    def test_contact_merger_triple_homonym_collision(self) -> None:
        """Vérifie le suffixe numérique (-2) lorsqu'un prénom+initiales entre 2 fois en collision."""
        with tempfile.TemporaryDirectory(prefix="test_homonym3_") as tmp_d:
            c_base: str = os.path.join(tmp_d, "contacts.txt")
            c_chat: str = os.path.join(tmp_d, "chats.txt")
            with open(c_base, "w", encoding="utf-8") as f_b:
                f_b.write("Camille Dupont = Camille D.\nCamille Durand = Camille Du.\n")
            with open(c_chat, "w", encoding="utf-8") as f_c:
                f_c.write("Camille Dumoulin = Camille D.\n")

            merger = ContactCatalogMerger(
                contacts_file=c_base,
                discovered_chats_file=c_chat,
                known_first_names={"camille"},
            )
            added, total = merger.merge_all()
            self.assertEqual((added, total), (1, 3))
            with open(c_base, "r", encoding="utf-8") as f_out:
                self.assertIn("Camille Dumoulin = Camille Du-2", f_out.read())
    def test_gui_runner_log_prompts_audit_and_chat_table_actions(self) -> None:
        """Valide le panneau de logs, les requêtes IA, la validation d'audit et le tableau des chats."""
        self.app.gate_new_name_var.set("Dossier_Workflow_GUI")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        self.app._toggle_log_panel()
        self.assertTrue(self.app.log_visible)
        self.app._append_log("Anonymisation en cours du lot 1")
        self.app._on_job_finished(1, "full")
        self.assertIn("arrêté", self.app.status_var.get())

        with patch("doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"):
            self.app._copy_selected_prompt()
        self.assertIn("Requête IA copiée", self.app.status_var.get())

        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_au:
            f_au.write("Sophie Valmont = Sophie V.\n")
        self.app._refresh_audit_list()
        self.app._approve_selected_audit()
        with open(paths["manual_contacts_file"], "r", encoding="utf-8") as f_m:
            self.assertIn("Sophie Valmont = Sophie V.", f_m.read())

        self.app.chat_filter_items = [
            {
                "platform": "WhatsApp",
                "conversation": "Conv_Projet",
                "participants": ["Camille Dupont", "Marc Lefevre"],
                "participants_display": "Camille Dupont, Marc Lefevre",
                "count": 8,
                "selected": True,
            },
            {
                "platform": "Teams",
                "conversation": "Canal_RH",
                "participants": ["Sophie Martin"],
                "participants_display": "Sophie Martin",
                "count": 3,
                "selected": False,
            },
        ]
        self.app._render_chat_filter_tree()
        self.app._sort_chats_by_column("platform")
        self.app._toggle_chat_row_by_id("0")
        self.app._set_all_chats_selected(True)
        self.assertTrue(all(it["selected"] for it in self.app.chat_filter_items))

        self.app.deanon_proposals = [
            {
                "token": "Dr V.",
                "proposed": "Dr Valmont",
                "alternatives": ["Dr Valmont", "Dr Vasseur"],
                "status": "2 choix probable(s)",
                "count": 1,
                "context": "...avec Dr V...",
                "apply": True,
            }
        ]
        self.app._render_deanon_tree()
        self.app.deanon_tree.selection_set("0")
        self.app._toggle_deanon_row_apply()
        self.assertFalse(self.app.deanon_proposals[0]["apply"])


if __name__ == "__main__":
    unittest.main()
