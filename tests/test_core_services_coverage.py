# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur DocumentTextUtils, DiscoveredContacts et WorkflowNavigator."""

import os
import tempfile
import time
import unittest
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.discovered_chats_builder import DiscoveredChatContactsBuilder
from doc_anonymizer.discovered_contacts_builder import DiscoveredEmailContactsBuilder
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.text_utils import DocumentTextUtils
from doc_anonymizer.workflow_navigator import WorkflowNavigator
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class TestCoreServicesCoverage(unittest.TestCase):
    """Couvre text_utils, discovered builders, navigator, settings et audit."""

    def test_text_utils_and_discovered_builders(self) -> None:
        """Valide nettoyage texte, périodes, SMS et découverte contacts/chats."""
        self.assertEqual(DocumentTextUtils.clean_extracted_text(""), "")
        self.assertIn(
            "Été", DocumentTextUtils.clean_extracted_text("Ã‰tÃ©\r\n\r\n\r\n\r\nFin")
        )
        self.assertEqual(
            DocumentTextUtils.normalize_identifier("Test+tag@Exemple.FR"),
            "test@exemple.fr",
        )
        self.assertEqual(
            DocumentTextUtils.normalize_any_phone("0032 470 12 34 56"),
            "+32470123456",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Acte du 15 août 2024"),
            "2024-08",
        )
        addrs = DocumentTextUtils.split_sms_addresses(
            "+33 6 00 00 00 01~0033600000002;test1@exemple.invalid"
        )
        self.assertEqual(addrs, ["0600000001", "0600000002", "test1@exemple.invalid"])
        with tempfile.TemporaryDirectory(prefix="test_core_svc_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n"
                    "discovered_contacts_file = disc_emails.txt\n"
                    "discovered_chats_file = disc_chats.txt\n"
                    "all_emails_file = audits/all_emails.txt\n"
                    "transcriptions_dir = extracted_texts\n"
                )
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\n")
            with open(
                os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8"
            ) as f_c:
                f_c.write("connu@exemple.invalid = Connu A.\n")

            cfg = PipelineConfig(ini_p)
            os.makedirs(os.path.join(tmp_d, "audits"), exist_ok=True)
            with open(cfg.all_emails_file, "w", encoding="utf-8") as f_ae:
                f_ae.write(
                    "connu@exemple.invalid\nmarc.lefevre@exemple.invalid|Marc Lefevre\n"
                )
            added_e, _ = DiscoveredEmailContactsBuilder(cfg).build_or_update()
            self.assertGreaterEqual(added_e, 1)

            chats_dir: str = os.path.join(cfg.transcriptions_dir, "2024-06", "Chats")
            os.makedirs(chats_dir, exist_ok=True)
            with open(
                os.path.join(chats_dir, "chat_test.txt"), "w", encoding="utf-8"
            ) as f_ch:
                f_ch.write(
                    "GOOGLE CHAT : Projet\n[2024-06-01] DE : Camille Dupont\n"
                    "Camille Dupont : Salut\n"
                )
            added_c, _ = DiscoveredChatContactsBuilder(cfg).build_or_update()
            self.assertGreaterEqual(added_c, 1)
    def test_navigator_settings_and_audit_review(self) -> None:
        """Valide WorkflowNavigator, WorkspaceSettingsManager et AuditReviewService."""
        with tempfile.TemporaryDirectory(prefix="test_nav_cfg_") as tmp_d:
            docs_d: str = os.path.join(tmp_d, "docs")
            os.makedirs(docs_d, exist_ok=True)
            nav = WorkflowNavigator(workspace_root=tmp_d, docs_dir=docs_d)
            self.assertFalse(nav.has_any_source())

            with open(os.path.join(docs_d, "note.txt"), "w", encoding="utf-8") as f_n:
                f_n.write("Contenu identique")
            with open(os.path.join(docs_d, "copie.txt"), "w", encoding="utf-8") as f_c:
                f_c.write("Contenu identique")
            self.assertTrue(nav.has_any_source())

            summaries: list = []
            nav.trigger_background_scan(on_complete=summaries.append)
            for _ in range(50):
                if summaries:
                    break
                time.sleep(0.02)
            self.assertTrue(summaries)
            first_sum = next(iter(summaries))
            self.assertEqual(first_sum["duplicates_count"], 2)
            self.assertIn("duplicates", first_sum["active_steps"])

            data_dir: str = os.path.join(tmp_d, "data")
            os.makedirs(data_dir, exist_ok=True)
            for fn in (
                "prenoms.txt",
                "villes_masquees.txt",
                "collisions_noms.txt",
                "mots_exclus.txt",
            ):
                with open(os.path.join(data_dir, fn), "w", encoding="utf-8") as f_d:
                    f_d.write("# Data\n")

            ctrl = AnonymizerGuiController(tmp_d)
            ini_p: str = ctrl.create_workspace("Dossier_Settings")
            paths = ctrl.resolve_workspace_paths(ini_p)
            loaded = WorkspaceSettingsManager.load_settings(ini_p)
            self.assertTrue(loaded["enable_ocr"])
            WorkspaceSettingsManager.save_settings(
                ini_p,
                {
                    **loaded,
                    "enable_ocr": False,
                    "whisper_model": "small",
                    "extra_locations": "Cherbourg",
                },
            )
            reloaded = WorkspaceSettingsManager.load_settings(ini_p)
            self.assertFalse(reloaded["enable_ocr"])
            self.assertEqual(reloaded["whisper_model"], "small")

            with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_au:
                f_au.write("Sophie Bernard = Sophie B.\nMotBruit = M.\n")
            AuditReviewService.approve_audit_mask(paths, "Sophie Bernard", "Sophie B.")
            AuditReviewService.exclude_audit_false_positive(paths, "MotBruit")
            masked_map, excluded = AuditReviewService.load_audit_decisions(paths)
            self.assertEqual(masked_map.get("sophie bernard"), "Sophie B.")
            self.assertIn("motbruit", excluded)
            self.assertEqual(len(AuditReviewService.load_audit_candidates(paths)), 2)
