# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
import gui_anonymizer


class TestContactSelectionFilter(unittest.TestCase):
    """Vérifie le chargement multi-CSV, la purge après retrait d'un carnet (CLI/GUI) et les SMS."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_contact_sel_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        with open(os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8") as f_p:
            f_p.write("camille\nmarc\nsophie\n")
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        self.ctrl: AnonymizerGuiController = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_gui_remove_linked_csv_refreshes_step2_tree(self) -> None:
        """Vérifie le flux GUI complet : Étape 1 -> Étape 2 -> retrait CSV -> Étape 2 purgée."""
        orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_root
        try:
            app = gui_anonymizer.AnonymizerGuiApp()
            app.withdraw()
            app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = orig_root
            self.skipTest(f"Environnement headless : {exc}")

        try:
            app.gate_new_name_var.set("Dossier_GUI_Retrait_CSV")
            app._confirm_gate_and_workspace()
            ini_path: str = app.current_ini_var.get()

            ext_dir: str = os.path.join(self.tmp_root, "carnets_gui")
            os.makedirs(ext_dir, exist_ok=True)
            csv_1: str = os.path.join(ext_dir, "carnet_a.csv")
            with open(csv_1, "w", encoding="utf-8") as f_c1:
                f_c1.write(
                    "First Name,Last Name,E-mail 1 - Value\n"
                    "Camille,Dupont,camille.dupont@exemple.fr\n"
                    "Marc,Lefevre,marc.lefevre@exemple.fr\n"
                )
            csv_2: str = os.path.join(ext_dir, "carnet_b.csv")
            with open(csv_2, "w", encoding="utf-8") as f_c2:
                f_c2.write(
                    "First Name,Last Name,E-mail 1 - Value\n"
                    "Camille,Dupont,camille.dupont@exemple.fr\n"
                    "Sophie,Martin,sophie.martin@exemple.fr\n"
                )

            app.controller.register_or_copy_sources(ini_path, [csv_1, csv_2], copy_external=False)
            app._show_page("setup")
            self.assertEqual(len(app.contacts_filter_tree.get_children()), 3)
            app._toggle_contact_row_by_id("0")
            app._persist_contact_filter_now()

            app._show_page("documents")
            target_iid: str = next(
                iid for iid in app.links_tree.get_children()
                if "carnet_b.csv" in str(app.links_tree.item(iid, "values"))
            )
            app.links_tree.selection_set(target_iid)
            app._remove_selected_linked_source()

            app._show_page("setup")
            rows_values = [tuple(app.contacts_filter_tree.item(iid, "values")) for iid in app.contacts_filter_tree.get_children()]
            visible_names = {str(alias_v) for _, alias_v, *_ in rows_values}
            self.assertEqual(visible_names, {"Camille Dupont", "Marc Lefevre"})
            camille_status: str = next(str(st_v) for st_v, alias_v, *_ in rows_values if str(alias_v) == "Camille Dupont")
            self.assertEqual(camille_status, "✓ Garder")
        finally:
            app.destroy()
            gui_anonymizer.ROOT_DIR = orig_root
    def test_removing_csv_purges_exclusive_contacts_and_keeps_shared_ones(self) -> None:
        """Vérifie la purge des contacts exclusifs au CSV retiré tout en gardant les communs."""
        ini_path: str = self.ctrl.create_workspace("Affaire_Retrait_CSV")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        ext_dir: str = os.path.join(self.tmp_root, "carnets_externes")
        os.makedirs(ext_dir, exist_ok=True)

        csv_1: str = os.path.join(ext_dir, "carnet_principal.csv")
        with open(csv_1, "w", encoding="utf-8") as f_csv1:
            f_csv1.write(
                "First Name,Last Name,Phone 1 - Value,E-mail 1 - Value\n"
                "Camille,Dupont,06 11 22 33 44,camille.dupont@exemple.fr\n"
                "Marc,Lefevre,06 55 66 77 88,marc.lefevre@exemple.fr\n"
            )
        csv_2: str = os.path.join(ext_dir, "carnet_secondaire.csv")
        with open(csv_2, "w", encoding="utf-8") as f_csv2:
            f_csv2.write(
                "First Name,Last Name,Phone 1 - Value,E-mail 1 - Value\n"
                "Camille,Dupont,06 11 22 33 44,camille.dupont@exemple.fr\n"
                "Sophie,Martin,06 99 88 77 66,sophie.martin@exemple.fr\n"
            )

        self.ctrl.register_or_copy_sources(ini_path, [csv_1, csv_2], copy_external=False)
        items_step2 = self.ctrl.load_contact_filter_items(ini_path)
        self.assertEqual(
            {str(it["display_name"]) for it in items_step2},
            {"Camille Dupont", "Marc Lefevre", "Sophie Martin"},
        )
        for it in items_step2:
            if it["display_name"] == "Camille Dupont":
                it["decision"] = "keep"
                it["selected"] = True
            elif it["display_name"] == "Sophie Martin":
                it["decision"] = "ignore"
                it["selected"] = False
        self.ctrl.save_contact_filter_selection(ini_path, items_step2)

        self.assertTrue(self.ctrl.remove_linked_source(ini_path, csv_2))
        after_remove_link = self.ctrl.load_contact_filter_items(ini_path)
        by_name = {str(it["display_name"]): it for it in after_remove_link}
        self.assertEqual(set(by_name.keys()), {"Camille Dupont", "Marc Lefevre"})
        self.assertEqual(by_name["Camille Dupont"]["decision"], "keep")
        with open(paths["contacts_file"], "r", encoding="utf-8") as f_ct:
            ct_txt: str = f_ct.read()
        self.assertIn("Camille Dupont", ct_txt)
        self.assertNotIn("Sophie Martin", ct_txt)

        copied_csv: str = self.ctrl.import_contacts_csv(ini_path, csv_2)
        self.assertIn("Sophie Martin", {str(it["display_name"]) for it in self.ctrl.load_contact_filter_items(ini_path)})
        os.remove(copied_csv)
        after_delete_local = self.ctrl.load_contact_filter_items(ini_path)
        self.assertEqual({str(it["display_name"]) for it in after_delete_local}, {"Camille Dupont", "Marc Lefevre"})

    def test_newly_imported_csv_contacts_default_to_selected_without_overwriting_previous_choices(self) -> None:
        ini_path: str = self.ctrl.create_workspace("Affaire_Filtre_Multi_CSV")
        paths = self.ctrl.resolve_workspace_paths(ini_path)

        csv_1: str = os.path.join(self.tmp_root, "contacts_google.csv")
        with open(csv_1, "w", encoding="utf-8") as f_csv1:
            f_csv1.write(
                "First Name,Last Name,Phone 1 - Value,E-mail 1 - Value\n"
                "Camille,Dupont,06 11 22 33 44,camille.dupont@exemple.fr\n"
                "Marc,Lefevre,06 55 66 77 88,marc.lefevre@exemple.fr\n"
            )
        self.ctrl.import_contacts_csv(ini_path, csv_1)
        items_1 = self.ctrl.load_contact_filter_items(ini_path)
        for it in items_1:
            keep_c: bool = str(it.get("display_name")) == "Camille Dupont"
            it["decision"] = "keep" if keep_c else "ignore"
            it["selected"] = keep_c
        self.ctrl.save_contact_filter_selection(ini_path, items_1)

        csv_2: str = os.path.join(self.tmp_root, "contacts_outlook.csv")
        with open(csv_2, "w", encoding="utf-8") as f_csv2:
            f_csv2.write(
                "First Name,Last Name,Phone 1 - Value,E-mail 1 - Value\n"
                "Sophie,Martin,06 99 88 77 66,sophie.martin@exemple.fr\n"
            )
        self.ctrl.import_contacts_csv(ini_path, csv_2)

        items_2 = self.ctrl.load_contact_filter_items(ini_path)
        state_by_name = {str(it.get("display_name")): bool(it.get("selected")) for it in items_2}
        self.assertEqual(
            state_by_name,
            {"Camille Dupont": True, "Marc Lefevre": False, "Sophie Martin": True},
        )
        self.ctrl.save_contact_filter_selection(ini_path, items_2)

        sms_xml: str = os.path.join(paths["sources_dir"], "sms_2024-06.xml")
        with open(sms_xml, "w", encoding="utf-8") as f_xml:
            f_xml.write(
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                "<smses>\n"
                '  <sms address="0611223344" date="1718442000000" type="1" body="SMS reçu pertinent de Camille." />\n'
                '  <sms address="0611223344" date="1718442300000" type="2" body="SMS envoyé par moi à Camille." />\n'
                '  <sms address="0655667788" date="1718442600000" type="1" body="SMS reçu hors sujet de Marc." />\n'
                "</smses>\n"
            )

        DocAnonymizerPipelineRunner(PipelineConfig(ini_path), prevent_sleep=False).run_all()

        merged_lots: str = ""
        for rp, _, files in os.walk(paths["results_dir"]):
            for fn in sorted(files):
                if fn.endswith(".txt"):
                    with open(os.path.join(rp, fn), "r", encoding="utf-8") as f_r:
                        merged_lots += f_r.read() + "\n"

        self.assertIn("SMS reçu pertinent de Camille.", merged_lots)
        self.assertIn("SMS envoyé par moi à Camille.", merged_lots)
        self.assertNotIn("hors sujet", merged_lots)


if __name__ == "__main__":
    unittest.main()
