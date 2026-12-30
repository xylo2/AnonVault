# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier ciblés pour l'import d'audit, le pré-scan et le lecteur vCard."""

import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from contact_normalizer.config_manager import ContactsConfig
from contact_normalizer.vcard_reader import VCardContactsReader
from doc_anonymizer.chat_prescanner import ChatContactPrescanner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.doc_extractor_bridge import create_document_extractor
from doc_anonymizer.manual_contacts_importer import AuditManualContactsImporter


class TestManualContactsAndPrescanner(unittest.TestCase):
    """Vérifie vCard (.vcf), AuditManualContactsImporter et ChatContactPrescanner."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_man_prescan_")
        os.makedirs(os.path.join(self.tmp_dir, "input_contacts"), exist_ok=True)
        os.makedirs(os.path.join(self.tmp_dir, "input_documents"), exist_ok=True)
        with open(
            os.path.join(self.tmp_dir, "prenoms.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("camille\njean\nsophie\nmarc\nclaire\n")
        with open(
            os.path.join(self.tmp_dir, "villes_masquees.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("lyon\nparis\n")
        with open(
            os.path.join(self.tmp_dir, "mots_exclus.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("tribunal\n")

        self.ini_path: str = os.path.join(self.tmp_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f_ini:
            f_ini.write(
                "[files]\ncsv_directory = input_contacts\n"
                "first_names_file = prenoms.txt\nlocations_file = villes_masquees.txt\n"
                "excluded_words_file = mots_exclus.txt\n[paths]\nroot_dir = .\n"
                "sources_dir = input_documents\ntranscriptions_dir = extracted_texts\n"
                "results_dir = anonymized_results\ncontacts_file = contacts.txt\n"
                "manual_contacts_file = manual_contacts.txt\n"
                "discovered_contacts_file = discovered_email_contacts.txt\n"
                "discovered_chats_file = discovered_chat_contacts.txt\n"
                "audit_report_file = audits/residual_names_audit.txt\n"
                "audit_copy_file = audits/residual_names_copy.txt\n"
                "[extraction]\nenable_ocr = false\nenable_audio = false\n"
            )
        self.config: PipelineConfig = PipelineConfig(self.ini_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_vcard_quoted_printable_folding_and_organization(self) -> None:
        """Vérifie le dépliage vCard, QUOTED-PRINTABLE et les fiches société."""
        vcf_p: str = os.path.join(self.tmp_dir, "input_contacts", "apple.vcf")
        with open(vcf_p, "w", encoding="utf-8") as f_vcf:
            f_vcf.write(
                "BEGIN:VCARD\nVERSION:3.0\nN:Dupont;Camille;Marie;;\n"
                "FN;ENCODING=QUOTED-PRINTABLE;CHARSET=UTF-8:Camille=20Dupont\n"
                "EMAIL;TYPE=INTERNET:camille.dupont@exemple.invalid\n"
                "TEL;TYPE=CELL:+33 6 00 00\n 00 01\nEND:VCARD\n"
                "BEGIN:VCARD\nVERSION:3.0\nORG:Cabinet AnonVault;Lyon\n"
                "EMAIL:contact@cabinet-sante.invalid\nEND:VCARD\n"
            )
        reader = VCardContactsReader(ContactsConfig(self.ini_path))
        mapped = dict(reader.parse_file(vcf_p))
        self.assertEqual(
            mapped.get("camille.dupont@exemple.invalid"), "Camille-Marie Dupont"
        )
        self.assertEqual(mapped.get("+33 6 00 0000 01"), "Camille-Marie Dupont")
        self.assertEqual(
            mapped.get("contact@cabinet-sante.invalid"), "Cabinet AnonVault Lyon"
        )
        self.assertEqual(reader.parse_file(os.path.join(self.tmp_dir, "abs.vcf")), [])

    def test_manual_contacts_importer_thresholds_and_exclusions(self) -> None:
        """Vérifie l'import des candidats d'audit au-dessus du seuil hors exclusions."""
        os.makedirs(os.path.dirname(self.config.audit_report_file), exist_ok=True)
        with open(self.config.manual_contacts_file, "w", encoding="utf-8") as f_m:
            f_m.write("Jean Dupont = Jean D.\n")
        with open(self.config.audit_report_file, "w", encoding="utf-8") as f_aud:
            f_aud.write(
                "Marc Valmont = A_MASQUER   # [  5x] doc1.txt\n"
                "Sophie Delacroix = Sophie D.   # [  4x] doc2.txt\n"
                "Tribunal Lyon = A_MASQUER   # [  6x] doc3.txt\n"
                "Claire Rare = A_MASQUER   # [  1x] doc4.txt\n"
            )
        rules = ContactRulesLoader(self.config)
        rules.load_all()
        importer = AuditManualContactsImporter(self.config, rules, min_occurrences=3)
        self.assertEqual(importer.import_high_confidence_from_audit(), 2)
        with open(self.config.manual_contacts_file, "r", encoding="utf-8") as f_m:
            content: str = f_m.read()
        self.assertIn("Marc Valmont = Marc V.", content)
        self.assertIn("Sophie Delacroix = Sophie D.", content)
        self.assertNotIn("Tribunal Lyon", content)
        self.assertNotIn("Claire Rare", content)

    def test_chat_prescanner_multi_formats_and_teams_mentions(self) -> None:
        """Vérifie le pré-scan (.vtt, .xml, .eml, JSON) et l'extraction Teams."""
        src_dir: str = self.config.sources_dir
        with open(os.path.join(src_dir, "reunion.vtt"), "w", encoding="utf-8") as f_vtt:
            f_vtt.write(
                "WEBVTT\n\n00:01:02.000 --> 00:01:05.000\n"
                "<v Claire Bernard>Contactez marc.lefevre@org.invalid svp.</v>\n"
            )
        with open(os.path.join(src_dir, "sms.xml"), "w", encoding="utf-8") as f_xml:
            f_xml.write(
                '<smses><sms address="0600000004" contact_name="Sophie Renard" body="Hi" /></smses>'
            )
        with open(os.path.join(src_dir, "mail.eml"), "w", encoding="utf-8") as f_eml:
            f_eml.write(
                "From: Alice Garnier <alice@org.invalid>\nSubject: Test\n\nCorps.\n"
            )
        with open(os.path.join(src_dir, "msg.json"), "w", encoding="utf-8") as f_js:
            json.dump(
                {
                    "participants": [
                        {"name": "Nicolas Moreau", "email": "nicolas@org.invalid"}
                    ],
                    "messages": [],
                },
                f_js,
            )

        prescanner = ChatContactPrescanner(
            sources_dir=src_dir,
            discovered_chats_file=self.config.discovered_chats_file,
            discovered_emails_file=self.config.discovered_contacts_file,
            known_first_names={"claire", "sophie", "marc"},
        )
        added_chats, added_emails = prescanner.prescan_sources()
        self.assertGreaterEqual(added_chats, 2)
        self.assertGreaterEqual(added_emails, 3)

        teams_file: str = os.path.join(self.tmp_dir, "flat_teams.json")
        with open(teams_file, "w", encoding="utf-8") as f_tm:
            json.dump(
                [
                    {
                        "messageType": "message",
                        "createdDateTime": "1730000000000",
                        "from": {
                            "user": {
                                "displayName": "Marc L.",
                                "userPrincipalName": "marc@org.invalid",
                            }
                        },
                        "content": "<p>Bonjour Claire</p>",
                    }
                ],
                f_tm,
            )
        res_teams = create_document_extractor(enable_ocr=False).extract_file(teams_file)
        self.assertIn("Bonjour Claire", next(iter(res_teams.documents)).content)
