# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés pour SmsFilterManager, SmsContactLinker, SmsPreviewService et SharedCoreUtils."""

import os
import tempfile
import unittest
from common.core_utils import SharedCoreUtils
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.sms_contact_linker import SmsContactLinker
from doc_anonymizer.sms_filter_manager import SmsFilterManager
from doc_anonymizer.sms_preview_service import SmsPreviewService
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestSmsServicesAndCoreUtilsCoverage(unittest.TestCase):
    """Couvre les services SMS et les primitives SharedCoreUtils."""

    def test_sms_filter_linker_and_preview_services(self) -> None:
        """Vérifie détection XML, filtrage, aperçu chronologique et liaison contact."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_SMS")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            xml_src = os.path.join(tmpdir, "backup_sms.xml")
            with open(xml_src, "w", encoding="utf-8") as f_x:
                f_x.write(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<smses count="3">\n'
                    '  <sms address="+33 6 11 22 33 44" date="1700000000000" type="1" body="Bonjour" contact_name="Julie"/>\n'
                    '  <sms address="0611223344" date="1700003600000" type="2" body="Réponse" contact_name="Julie"/>\n'
                    '  <sms address="38000" date="1700007200000" type="1" body="Code 1234"/>\n'
                    "</smses>\n"
                )
            self.assertTrue(SmsFilterManager.is_sms_backup_xml(xml_src))
            self.assertTrue(SmsFilterManager.is_short_number("38000"))
            self.assertFalse(SmsFilterManager.is_short_number("0611223344"))

            importer = ContactCatalogImporter(paths, ini_p)
            sms_mgr = SmsFilterManager(paths, importer)
            imported_xml = sms_mgr.import_export_file(xml_src, move=False)
            self.assertTrue(os.path.isfile(imported_xml))
            self.assertEqual(len(sms_mgr.list_export_files()), 1)

            items = sms_mgr.load_number_filter_items()
            self.assertEqual(len(items), 2)
            for it in items:
                it["selected"] = it["phone"] == "0611223344"
            self.assertEqual(sms_mgr.save_number_filter_selection(items), 1)
            self.assertEqual(len(sms_mgr.load_number_filter_items()), 2)
            preview = SmsPreviewService.load_preview_messages(
                [imported_xml], "0611223344", sample_size=1
            )
            self.assertEqual(preview["total"], 2)
            self.assertEqual(len(preview["first"]), 1)
            self.assertEqual(len(preview["last"]), 1)

            linker = SmsContactLinker(paths)
            created_n = linker.create_contact_for_phone("0655667788", "Paul Martin")
            self.assertEqual(created_n, "Paul Martin")
            assigned_n = linker.assign_phone_to_existing_contact(
                "0611223344",
                {
                    "display_name": "Paul Martin",
                    "alias": "Marc P.",
                    "identifiers": ["0655667788"],
                },
                [],
            )
            self.assertEqual(assigned_n, "Paul Martin")

    def test_shared_core_utils_methods(self) -> None:
        """Couvre normalisation, résolution config, dictionnaires et écriture atomique."""
        self.assertEqual(SharedCoreUtils.normalize_token("  Été! "), "ete")
        self.assertEqual(
            SharedCoreUtils.normalize_compact_text("  Jean-Luc   Dupont! "),
            "jean-luc dupont",
        )
        self.assertEqual(
            SharedCoreUtils.normalize_fr_phone("0033 6 12 34 56 78"), "0612345678"
        )
        self.assertEqual(
            SharedCoreUtils.normalize_identifier("Alice+tag@Exemple.FR"),
            "alice@exemple.fr",
        )
        self.assertEqual(SharedCoreUtils.normalize_identifier(""), "")
        self.assertEqual(SharedCoreUtils.format_duration(3665.0), "1 h 01 min 5s")

        with tempfile.TemporaryDirectory() as tmpdir:
            words_p = os.path.join(tmpdir, "mots.txt")
            SharedCoreUtils.atomic_write_text(words_p, "# commentaire\nParis\nLyon\n")
            self.assertEqual(
                SharedCoreUtils.load_first_names_set(words_p), {"paris", "lyon"}
            )
            self.assertEqual(
                SharedCoreUtils.load_locations_set(words_p), {"paris", "lyon"}
            )
            resolved = SharedCoreUtils.resolve_config_path("custom.ini", tmpdir)
            self.assertTrue(resolved.endswith("custom.ini"))


if __name__ == "__main__":
    unittest.main()
