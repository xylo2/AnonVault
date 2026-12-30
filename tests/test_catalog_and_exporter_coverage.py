# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés pour ContactCatalogImporter, DeanonCatalogLoader et LawyerDossierExporter."""

import json
import os
import tempfile
import unittest
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestCatalogAndExporterCoverage(unittest.TestCase):
    """Couvre l'import CSV/vCard, la purge, le catalogue déanon et l'export avocat."""

    def test_contact_catalog_importer_sync_and_purge(self) -> None:
        """Vérifie l'importation CSV/vCard, le calcul d'activité et la purge."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Catalog")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            csv_src = os.path.join(tmpdir, "contacts_google.csv")
            with open(csv_src, "w", encoding="utf-8") as f_c:
                f_c.write(
                    "First Name,Last Name,E-mail 1 - Value,Phone 1 - Value\n"
                    "Camille,Dupont,camille@exemple.invalid,06 11 22 33 44\n"
                    "Paul,Martin,paul@exemple.invalid,06 55 66 77 88\n"
                )
            vcf_src = os.path.join(tmpdir, "contacts_apple.vcf")
            with open(vcf_src, "w", encoding="utf-8") as f_v:
                f_v.write(
                    "BEGIN:VCARD\nVERSION:3.0\nFN:Alice Roy\nTEL:0699887766\nEND:VCARD\n"
                )
            self.assertTrue(ContactCatalogImporter.is_contact_catalog_file(csv_src))
            self.assertTrue(ContactCatalogImporter.is_contact_catalog_file(vcf_src))

            imp = ContactCatalogImporter(paths, ini_p)
            dest_csv = imp.import_contact_file(csv_src)
            imp.import_contact_file(vcf_src)
            items = imp.load_filter_items()
            self.assertGreaterEqual(len(items), 3)
            for it in items:
                it["decision"] = "keep"
            self.assertGreaterEqual(imp.save_filter_selection(items), 3)

            os.remove(dest_csv)
            self.assertTrue(imp.sync_active_catalog_sources())
            after_items = imp.load_filter_items()
            self.assertEqual(len(after_items), 1)

    def test_deanon_catalog_loader_and_lawyer_exporter(self) -> None:
        """Couvre DeanonCatalogLoader (coffre, dates, lieux, docs) et LawyerDossierExporter."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Deanon_Cat")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            with open(ini_p, "a", encoding="utf-8") as f_i:
                f_i.write(
                    "\n[anonymization]\nmasked_birth_dates = 14/07/1985\n[anonymizer]\nextra_locations = Boulon\n"
                )
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                f_m.write(
                    "Camille Dupont = Camille D.\n14/07/1985 = [DATE_MASQUEE]\nBoulon = [LIEU_MASQUE]\n"
                )
            with open(paths["mapping_file"], "w", encoding="utf-8") as f_mp:
                json.dump(
                    {
                        "0611223344": {
                            "alias": "Camille D.",
                            "real_name": "Camille Dupont",
                        }
                    },
                    f_mp,
                )

            loader = DeanonCatalogLoader(paths)
            loader.load_all()
            self.assertIn("Camille D.", loader.alias_to_candidates)
            self.assertIn("14/07/1985", loader.known_dates)
            self.assertIn("Boulon", loader.known_locations)

            trans_doc = os.path.join(
                paths["transcriptions_dir"],
                "2026-03",
                "Documents",
                "contrat_2026-03.txt",
            )
            os.makedirs(os.path.dirname(trans_doc), exist_ok=True)
            with open(trans_doc, "w", encoding="utf-8") as f_t:
                f_t.write("Contrat signé en mars 2026 par Camille Dupont.")

            exporter = LawyerDossierExporter(
                results_dir=paths["results_dir"],
                export_dir=os.path.join(tmpdir, "pack_avocat"),
                transcriptions_dir=paths["transcriptions_dir"],
                sources_dir=paths["sources_dir"],
                mapping_file=paths["mapping_file"],
            )
            cnt, out_dir = exporter.export_lawyer_pack()
            self.assertEqual(cnt, 1)
            self.assertTrue(
                os.path.isfile(os.path.join(out_dir, "Pack_Avocat_Complet.zip"))
            )
            cnt_ai, _, zip_ai = exporter.export_ai_complete_dossier(
                "Synthèse nominative.", create_zip=True
            )
            self.assertEqual(cnt_ai, 1)
            self.assertTrue(os.path.isfile(zip_ai))


if __name__ == "__main__":
    unittest.main()
