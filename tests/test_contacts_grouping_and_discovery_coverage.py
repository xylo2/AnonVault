# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés pour ContactGroupingService, ContactLiveDiscoveryLoader et CleanContactsRosterExporter."""

import os
import tempfile
import unittest
from text_anonymizer import AiFollowupPromptBuilder
from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter
from doc_anonymizer.contact_discovery_loader import ContactLiveDiscoveryLoader
from contact_normalizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.workspace_manager import WorkspaceManager
from doc_anonymizer.workspace_reset_service import WorkspaceResetService


class TestContactsGroupingAndDiscoveryCoverage(unittest.TestCase):
    """Couvre fusion/défusion, découverte SMS/chats, export nettoyé et reset."""

    def test_contact_grouping_merge_split_and_overrides(self) -> None:
        """Vérifie merge_contact_items, split_contact_item et apply_overrides_to_items."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Group")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            svc = ContactGroupingService(paths)
            self.assertEqual(svc.load_overrides(), {"merges": {}, "splits": {}})

            item_a = {
                "display_name": "Camille Dupont",
                "alias": "Camille D.",
                "identifiers": ["0611223344"],
                "count": 4,
                "decision": "keep",
                "selected": True,
            }
            item_b = {
                "display_name": "Camille Pro",
                "alias": "Camille P.",
                "identifiers": ["camille.pro@exemple.invalid"],
                "count": 2,
                "decision": "undecided",
                "selected": True,
            }
            merged_name = svc.merge_contact_items(
                [item_a, item_b], "Camille Dupont", [item_a, item_b]
            )
            self.assertEqual(merged_name, "Camille Dupont")
            applied = svc.apply_overrides_to_items([item_a, item_b])
            self.assertEqual(len(applied), 1)
            self.assertTrue(svc.is_grouped_contact(applied[0]))
            self.assertEqual(applied[0]["count"], 6)

            split_cnt = svc.split_contact_item(applied[0], applied)
            self.assertGreaterEqual(split_cnt, 2)
            after_split = svc.apply_overrides_to_items([item_a, item_b])
            self.assertGreaterEqual(len(after_split), 2)

    def test_discovery_loader_clean_exporter_and_reset_services(self) -> None:
        """Couvre ContactLiveDiscoveryLoader, CleanContactsRosterExporter, AiFollowup et Reset."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Disc")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            with open(
                os.path.join(paths["sources_dir"], "sms_2026.xml"),
                "w",
                encoding="utf-8",
            ) as f_s:
                f_s.write(
                    '<?xml version="1.0"?><smses count="1"><sms address="+33622334455" date="1700000000000" type="1" body="Test" contact_name="Claire Martin"/></smses>\n'
                )
            with open(
                os.path.join(paths["sources_dir"], "WhatsApp_Paul.txt"),
                "w",
                encoding="utf-8",
            ) as f_w:
                f_w.write("[01/03/2026 09:00] Paul Moreau : Salut\n")
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                f_m.write("Lucie Bernard = Lucie B.\n0633445566 = Lucie B.\n")
            with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
                f_c.write("Alice Roy = Alice R.\n0644556677 = Alice R.\n")

            grouped: dict = {}
            known: set = set()
            ContactLiveDiscoveryLoader.load_catalog_and_txt(paths, grouped, known)
            ContactLiveDiscoveryLoader.inject_rule_files(
                [(paths["manual_contacts_file"], "Audit")], grouped, known
            )
            ContactLiveDiscoveryLoader.inject_from_sms_and_chats(paths, grouped, known)
            items = list(grouped.values())
            ContactLiveDiscoveryLoader.apply_decisions_to_items(
                paths, items, {"alice roy": "keep"}
            )
            ContactLiveDiscoveryLoader.sync_selected_extraction_file(
                paths, ["0644556677"]
            )
            self.assertTrue(os.path.isfile(paths["selected_extraction_contacts_file"]))

            self.assertEqual(
                CleanContactsRosterExporter.allowed_decisions_for_scope("keep"),
                {"keep"},
            )
            self.assertEqual(
                CleanContactsRosterExporter.allowed_decisions_for_scope("undecided"),
                {"undecided"},
            )
            self.assertGreaterEqual(
                CleanContactsRosterExporter.count_exportable_contacts(items), 1
            )
            out_vcf = os.path.join(tmpdir, "clean.vcf")
            CleanContactsRosterExporter.export_to_file(
                ini_p, items, out_vcf, CleanContactsRosterExporter.FORMAT_VCARD
            )
            self.assertTrue(os.path.isfile(out_vcf))

            prompt = AiFollowupPromptBuilder.build_followup_prompt(
                "Peux-tu fournir l'attestation manquante ?",
                new_batch_files=["lot_01.txt"],
                extra_notes="Précision utile",
            )
            self.assertIn("attestation manquante", prompt)
            self.assertEqual(
                AiFollowupPromptBuilder.list_recent_batch_files(paths["results_dir"]),
                [],
            )

            with open(
                os.path.join(paths["transcriptions_dir"], "doc.txt"),
                "w",
                encoding="utf-8",
            ) as f_t:
                f_t.write("contenu")
            self.assertGreaterEqual(
                WorkspaceResetService.reset_processing_outputs(paths), 1
            )


if __name__ == "__main__":
    unittest.main()
