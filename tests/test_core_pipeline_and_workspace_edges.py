# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des cas limites de pipeline, workspace, liens et désanonymisation."""

import configparser
import json
import os
import tempfile
import unittest
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestCorePipelineAndWorkspaceEdges(unittest.TestCase):
    """Couvre les branches métier restantes sans mocks superflus."""

    def test_workspace_ini_migration_and_linked_sources_storage_edges(self) -> None:
        """Exerce _ensure_contacts_ini_keys, classify_storage_location et liens manquants."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Migration_INI")
            ws_dir = os.path.dirname(ini_p)

            cfg = configparser.ConfigParser()
            cfg.read(ini_p, encoding="utf-8")
            cfg.set("files", "csv_directory", os.path.join(tmpdir, "hors_dossier"))
            cfg.remove_option("files", "output_file")
            with open(ini_p, "w", encoding="utf-8") as f_ini:
                cfg.write(f_ini)

            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            self.assertEqual(paths["workspace_root"], ws_dir)
            cfg_after = configparser.ConfigParser()
            cfg_after.read(ini_p, encoding="utf-8")
            self.assertTrue(cfg_after.get("files", "csv_directory").startswith(ws_dir))

            mgr = LinkedSourcesManager(ws_dir)
            missing_f = os.path.join(tmpdir, "disparu.txt")
            with open(missing_f, "w", encoding="utf-8") as f_m:
                f_m.write("temp")
            self.assertEqual(mgr.add_links([missing_f]), 1)
            os.remove(missing_f)
            files, missing = mgr.expand_linked_files(set())
            self.assertEqual(files, [])
            self.assertEqual(missing, [os.path.normpath(os.path.abspath(missing_f))])

            is_unc, lbl_unc = LinkedSourcesManager.classify_storage_location(
                "//NAS/Docs"
            )
            self.assertTrue(is_unc)
            self.assertIn("NAS", lbl_unc)
            is_drv, lbl_drv = LinkedSourcesManager.classify_storage_location(
                "E:/Archives/doc.pdf", workspace_root="C:/Users/Test/AnonVault"
            )
            self.assertTrue(is_drv)
            self.assertIn("E:", lbl_drv)

    def test_contact_importer_activity_and_pipeline_mp_second_pass(self) -> None:
        """Exerce l'agrégation d'activité SMS/Chats et le pool multi-processus."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_MP_SecondPass")
            paths = wm.resolve_workspace_paths(ini_p)

            with open(
                os.path.join(tmpdir, "prenoms.txt"), "w", encoding="utf-8"
            ) as f_pr:
                f_pr.write("camille\nsophie\nmarc\nalice\n")
            cfg_ini = configparser.ConfigParser()
            cfg_ini.read(ini_p, encoding="utf-8")
            cfg_ini.set(
                "files", "first_names_file", os.path.join(tmpdir, "prenoms.txt")
            )
            with open(ini_p, "w", encoding="utf-8") as f_ini:
                cfg_ini.write(f_ini)

            audits_dir = os.path.join(paths["workspace_root"], "audits")
            os.makedirs(audits_dir, exist_ok=True)
            with open(
                os.path.join(audits_dir, ".sms_numbers_cache.json"),
                "w",
                encoding="utf-8",
            ) as f_sc:
                json.dump({"stats": {"0611223344": {"count": 4}}}, f_sc)
            with open(
                os.path.join(audits_dir, ".chats_filter_cache.json"),
                "w",
                encoding="utf-8",
            ) as f_cc:
                json.dump(
                    {"metas": [{"participants": ["Camille Dupont"], "count": 6}]}, f_cc
                )

            with open(paths["contacts_file"], "w", encoding="utf-8") as f_ct:
                f_ct.write("Camille Dupont = Camille D.\n0611223344 = Camille D.\n")

            imp = ContactCatalogImporter(paths, ini_p)
            items = imp.load_filter_items()
            self.assertEqual(items[0]["count"], 4)
            self.assertEqual(imp.save_filter_selection(items), 2)

            for idx in range(1, 5):
                doc_p = os.path.join(
                    paths["sources_dir"], f"2026-02-0{idx}_piece_{idx}.txt"
                )
                with open(doc_p, "w", encoding="utf-8") as f_doc:
                    f_doc.write(
                        f"Pièce {idx} : message de Sophie Martin (sophie.martin@cabinet.fr) "
                        f"à Camille Dupont concernant Marc Lefevre.\n"
                    )

            cfg = PipelineConfig(ini_p)
            cfg.enable_ocr = False
            cfg.enable_audio = False
            runner = DocAnonymizerPipelineRunner(config=cfg, prevent_sleep=False)
            runner.run_all()
            lots = [
                os.path.join(rp, fn)
                for rp, _, fs in os.walk(paths["results_dir"])
                for fn in fs
                if fn.endswith(".txt")
            ]
            self.assertTrue(lots)
            with open(lots[0], "r", encoding="utf-8") as f_lot:
                content = f_lot.read()
            self.assertNotIn("Sophie Martin", content)
            self.assertNotIn("Marc Lefevre", content)

    def test_deanon_probable_choices_and_generic_tokens_resolution(self) -> None:
        """Exerce _find_probable_choices, initiales seules et tokens génériques."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Deanon_Edges")
            paths = wm.resolve_workspace_paths(ini_p)

            with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
                json.dump(
                    {
                        "0600000001": {
                            "alias": "Camille D.",
                            "real_name": "Camille Dupont",
                        },
                        "0600000002": {
                            "alias": "Camille D.",
                            "real_name": "Camille Durand",
                        },
                    },
                    f_m,
                )
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_man:
                f_man.write(
                    "0600000003 = TEL_001\n"
                    "test@exemple.invalid = EMAIL_001\n"
                    "14/07/1985 = [DATE_MASQUEE]\n"
                    "Caen = [LIEU_MASQUE]\n"
                )

            deanon = DocumentDeanonymizer(paths)
            sample_ai = (
                "Camille D. et Mme D. échangent avec TEL_001 et EMAIL_001 "
                "le [DATE_MASQUEE] à [LIEU_MASQUE] (dossier extracted_texts/2026-02/PDF/a_D..txt)."
            )
            props = deanon.analyze_text(sample_ai)
            by_tok = {p["token"]: p for p in props}
            self.assertIn("Camille Dupont", by_tok["Camille D."]["alternatives"])
            self.assertIn("Camille Durand", by_tok["Camille D."]["alternatives"])
            self.assertIn("Mme Dupont", by_tok["Mme D."]["alternatives"])
            self.assertEqual(by_tok["TEL_001"]["proposed"], "0600000003")
            self.assertEqual(by_tok["EMAIL_001"]["proposed"], "test@exemple.invalid")


if __name__ == "__main__":
    unittest.main()
