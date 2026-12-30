# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la découverte des contacts e-mails et fils (Étapes 2, 4 et 6)."""

from email.message import EmailMessage
import json
import mailbox
import os
import tempfile
import unittest
from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestEmailThreadsStep2AndStep4(unittest.TestCase):
    """Vérifie le parcours complet des archives e-mails de l'étape 2 à l'étape 6."""

    @staticmethod
    def _build_sample_mbox(mbox_path: str) -> None:
        """Crée une archive .mbox contenant deux fils de discussion distincts."""
        box = mailbox.mbox(mbox_path)
        try:
            m1 = EmailMessage()
            m1["From"] = "Claire Dupont <claire@cabinet.test>"
            m1["To"] = "moi@exemple.test"
            m1["Subject"] = "Dossier Divorce"
            m1["Date"] = "Mon, 12 Jan 2026 09:30:00 +0100"
            m1.set_content("Voici la première pièce du dossier.")
            box.add(m1)

            m2 = EmailMessage()
            m2["From"] = "moi@exemple.test"
            m2["To"] = "claire@cabinet.test"
            m2["Subject"] = "Re: Dossier Divorce"
            m2["Date"] = "Tue, 13 Jan 2026 14:15:00 +0100"
            m2.set_content("Bien reçu, merci Maître.")
            box.add(m2)

            m3 = EmailMessage()
            m3["From"] = "pub@newsletter.test"
            m3["To"] = "moi@exemple.test"
            m3["Subject"] = "Promo week-end"
            m3["Date"] = "Wed, 14 Jan 2026 08:00:00 +0100"
            m3.set_content("Offre promotionnelle à ignorer.")
            box.add(m3)
        finally:
            box.close()

    def test_step2_contacts_step4_threads_preview_and_step6_extraction(self) -> None:
        """Valide l'injection étape 2, le filtrage étape 4, l'aperçu et l'extraction."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws_mgr = WorkspaceManager(tmp_dir)
            ini_path = ws_mgr.create_workspace("Test_Emails")
            paths = ws_mgr.resolve_workspace_paths(ini_path)
            mbox_path = os.path.join(paths["sources_dir"], "export_mail.mbox")
            self._build_sample_mbox(mbox_path)

            importer = ContactCatalogImporter(paths, ini_path)
            contact_items = importer.load_filter_items()
            by_mail = {
                next(iter(it.get("identifiers", [])), ""): it
                for it in contact_items
                if it.get("identifiers")
            }
            self.assertIn("claire@cabinet.test", by_mail)
            self.assertEqual(
                by_mail["claire@cabinet.test"]["display_name"], "Claire Dupont"
            )
            self.assertIn("pub@newsletter.test", by_mail)

            for it in contact_items:
                idents = it.get("identifiers", [])
                keep = "claire@cabinet.test" in idents
                it["decision"] = "keep" if keep else "ignore"
                it["selected"] = keep
            importer.save_filter_selection(contact_items)

            chat_mgr = ChatFilterManager(paths, importer)
            threads = chat_mgr.load_conversation_filter_items()
            self.assertEqual(len(threads), 1)
            self.assertEqual(threads[0]["platform"], "Email")
            self.assertEqual(threads[0]["conversation"], "Dossier Divorce")
            self.assertEqual(threads[0]["count"], 2)

            preview = ChatPreviewService.load_preview_messages(
                mbox_path, subject_filter="Dossier Divorce"
            )
            self.assertGreaterEqual(int(preview["total"]), 2)

            chat_mgr.save_conversation_filter_selection(threads)
            wl_subj = os.path.join(
                paths["contacts_dir"], "whitelist_email_subjects.json"
            )
            self.assertTrue(os.path.isfile(wl_subj))
            with open(wl_subj, "r", encoding="utf-8") as f_s:
                self.assertEqual(json.load(f_s), ["Dossier Divorce"])

            cfg = PipelineConfig(ini_path)
            runner = DocumentExtractionRunner(cfg)
            phones, emails = runner.load_all_filter_contacts()
            written = runner.process_single_file(
                mbox_path, phones, emails, set(), set(), set(), set()
            )
            self.assertEqual(len(written), 1)
            with open(written[0], "r", encoding="utf-8") as f_out:
                extracted_txt = f_out.read()
            self.assertIn("Dossier Divorce", extracted_txt)
            self.assertNotIn("Promo week-end", extracted_txt)


if __name__ == "__main__":
    unittest.main()
