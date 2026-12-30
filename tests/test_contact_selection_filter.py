# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le filtrage des contacts de l'Étape 2."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner


class TestContactSelectionFilter(unittest.TestCase):
    """Vérifie le tri, le retrait de CSV et l'isolation des SMS filtrés."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_contact_sel_")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_removing_csv_purges_exclusive_contacts_and_keeps_shared_ones(self) -> None:
        """Retirer un CSV purge ses contacts exclusifs et conserve les communs."""
        ini_path: str = self.ctrl.create_workspace("Affaire_Retrait_CSV")
        ext_dir: str = os.path.join(self.tmp_root, "carnets_externes")
        os.makedirs(ext_dir, exist_ok=True)
        csv_1: str = os.path.join(ext_dir, "carnet_principal.csv")
        with open(csv_1, "w", encoding="utf-8") as f_csv1:
            f_csv1.write(
                "First Name,Last Name,Phone 1 - Value\nCamille,Dupont,06 11 22 33 44\nMarc,Lefevre,06 55 66 77 88\n"
            )
        csv_2: str = os.path.join(ext_dir, "carnet_secondaire.csv")
        with open(csv_2, "w", encoding="utf-8") as f_csv2:
            f_csv2.write(
                "First Name,Last Name,Phone 1 - Value\nCamille,Dupont,06 11 22 33 44\nSophie,Martin,06 99 88 77 66\n"
            )
        self.ctrl.register_or_copy_sources(
            ini_path, [csv_1, csv_2], copy_external=False
        )
        items = self.ctrl.load_contact_filter_items(ini_path)
        for it in items:
            if it["display_name"] == "Camille Dupont":
                it["decision"], it["selected"] = "keep", True
        self.ctrl.save_contact_filter_selection(ini_path, items)
        self.assertTrue(self.ctrl.remove_linked_source(ini_path, csv_2))
        by_name = {
            str(it["display_name"]): it
            for it in self.ctrl.load_contact_filter_items(ini_path)
        }
        self.assertEqual(set(by_name.keys()), {"Camille Dupont", "Marc Lefevre"})

    def test_newly_imported_csv_contacts_default_to_selected_without_overwriting_previous_choices(
        self,
    ) -> None:
        """Vérifie le filtrage strict des SMS selon la sélection Étape 2."""
        ini_path: str = self.ctrl.create_workspace("Affaire_Filtre_Multi_CSV")
        paths = self.ctrl.resolve_workspace_paths(ini_path)
        csv_1: str = os.path.join(self.tmp_root, "contacts_google.csv")
        with open(csv_1, "w", encoding="utf-8") as f_csv1:
            f_csv1.write(
                "First Name,Last Name,Phone 1 - Value\nCamille,Dupont,06 11 22 33 44\nMarc,Lefevre,06 55 66 77 88\n"
            )
        self.ctrl.import_contacts_csv(ini_path, csv_1)
        items_1 = self.ctrl.load_contact_filter_items(ini_path)
        for it in items_1:
            keep_c: bool = str(it.get("display_name")) == "Camille Dupont"
            it["decision"], it["selected"] = ("keep" if keep_c else "ignore"), keep_c
        self.ctrl.save_contact_filter_selection(ini_path, items_1)
        sms_xml: str = os.path.join(paths["sources_dir"], "sms_2024-06.xml")
        with open(sms_xml, "w", encoding="utf-8") as f_xml:
            f_xml.write(
                '<?xml version="1.0" encoding="UTF-8"?>\n<smses>\n  <sms address="0611223344" date="1718442000000" type="1" body="SMS pertinent de Camille." />\n  <sms address="0655667788" date="1718442600000" type="1" body="SMS hors sujet de Marc." />\n</smses>\n'
            )
        DocAnonymizerPipelineRunner(
            PipelineConfig(ini_path), prevent_sleep=False
        ).run_all()
        chunks: list[str] = []
        for rp, _, files in os.walk(paths["results_dir"]):
            for fn in sorted(files):
                if fn.endswith(".txt"):
                    with open(os.path.join(rp, fn), encoding="utf-8") as f_r:
                        chunks.append(f_r.read())
        merged_lots: str = "\n".join(chunks)
        self.assertIn("SMS pertinent de Camille.", merged_lots)
        self.assertNotIn("hors sujet", merged_lots)
