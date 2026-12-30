# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sans mocks pour remonter la couverture des modules cœur."""

import os
import stat
import tempfile
import unittest
from common.core_utils import SharedCoreUtils
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.deanon_file_io import DeanonFileIO
import doc_anonymizer.gui_ai_prompt_templates as prompt_tpl
import doc_anonymizer.gui_page_titles as page_titles
from doc_anonymizer.sms_preview_service import SmsPreviewService
from tools.copy_unmasked_transcriptions import UnmaskedTranscriptionCopier


class TestCoverageCoreBoost(unittest.TestCase):
    """Couvre config_manager, core_utils, preview_services, deanon_io et copier."""

    def test_config_manager_and_core_utils_branches(self) -> None:
        """Exerce tous les paramètres INI, le sel automatique et SharedCoreUtils."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "custom.ini")
            with open(ini_p, "w", encoding="utf-8") as f_ini:
                f_ini.write(
                    "[paths]\nroot_dir = .\nsources_dir = src\ntranscriptions_dir = tr\n"
                    "results_dir = res\ncontacts_file = c.txt\nmanual_contacts_file = m.txt\n"
                    "discovered_contacts_file = de.txt\ndiscovered_chats_file = dc.txt\n"
                    "audit_report_file = aud.txt\naudit_copy_file = cp.txt\n"
                    "[anonymization]\nmain_character_name = Moi\nfile_prefix = anon_\n"
                    "max_batch_bytes = 50000\nmax_batch_files = 10\nfiles_per_folder = 5\n"
                    "min_audit_occurrences = 2\nmask_ssn = false\nmask_addresses = false\n"
                    "mask_urls = false\nmask_financial_and_admin_ids = false\n"
                    "numbered_placeholders = true\nvisual_pdf_redaction = true\n"
                    "clean_metadata_before_export = false\nmasked_birth_dates = 1985-07-14, 02/05/2013, bad\n"
                    "[extraction]\nenable_ocr = false\nenable_audio = false\nenable_diarization = false\n"
                    "ignore_google_chat_images = false\nwhisper_model = small\ndefer_heavy_files = false\n"
                    "heavy_file_threshold_mb = 12.5\nextraction_workers = 2\n"
                    "date_from = 2024-01-01\ndate_to = 2024-12-31\nignored_dirs = d1, d2\n"
                    "[anonymizer]\nextra_locations = Caen, Bayeux\n"
                    "[domain_aliases]\nchu-caen = CHU de Caen\n"
                )
            cfg = PipelineConfig(ini_p)
            self.assertEqual(cfg.whisper_model, "small")
            self.assertEqual(cfg.extraction_workers, 2)
            self.assertIn("caen", cfg.masked_locations)
            self.assertEqual(cfg.domain_aliases.get("chu-caen"), "CHU de Caen")
            self.assertIsNotNone(cfg.custom_birth_date_pattern)
            self.assertTrue(os.path.isfile(os.path.join(tmpdir, ".secret_salt")))
            cfg2 = PipelineConfig(ini_p)
            self.assertEqual(cfg2.secret_salt, cfg.secret_salt)

            ro_file = os.path.join(tmpdir, "ro.txt")
            SharedCoreUtils.atomic_write_text(ro_file, "v1")
            os.chmod(ro_file, stat.S_IREAD)
            SharedCoreUtils.atomic_write_text(ro_file, "v2")
            with open(ro_file, "r", encoding="utf-8") as f_r:
                self.assertEqual(f_r.read(), "v2")
            self.assertEqual(SharedCoreUtils.format_duration(119.96), "2 min 0s")
            self.assertGreaterEqual(len(prompt_tpl.AI_PROMPT_TEMPLATES), 6)
            self.assertIn("gate", page_titles.PAGE_TITLES)

    def test_preview_services_deanon_io_and_copier_branches(self) -> None:
        """Exerce ChatPreviewService, SmsPreviewService, DeanonFileIO et Copier."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chat_f = os.path.join(tmpdir, "chat.txt")
            with open(chat_f, "w", encoding="utf-8") as f_c:
                f_c.write(
                    "=== EN-TÊTE ===\n"
                    "[2026-03-01 09:00] Alice : Bonjour\n"
                    "Suite du premier message\n"
                    "[2026-03-01 09:05] Bob : Réponse\n"
                )
            prev_c = ChatPreviewService.load_preview_messages(chat_f, sample_size=1)
            self.assertEqual(prev_c["total"], 2)

            sms_f = os.path.join(tmpdir, "sms.xml")
            with open(sms_f, "w", encoding="utf-8") as f_s:
                f_s.write(
                    '<smses><sms address="0600000001" date="bad" type="1" body="Sans date"/>'
                    '<mms address="0600000001" date="1700000000000" msg_box="2">'
                    '<parts><part ct="text/plain" text="Texte MMS"/></parts></mms></smses>'
                )
            prev_s = SmsPreviewService.load_preview_messages(
                [sms_f], "0600000001", sample_size=1
            )
            self.assertEqual(prev_s["total"], 2)
            self.assertEqual(
                SmsPreviewService._format_timestamp_ms("999999999999999999"),
                "Date inconnue",
            )

            rtf_p = os.path.join(tmpdir, "doc.rtf")
            with open(rtf_p, "w", encoding="utf-8") as f_r:
                f_r.write(r"{\rtf1\ansi Texte RTF de test}")
            self.assertIn("Texte RTF de test", DeanonFileIO.read_document_text(rtf_p))
            out_rtf = DeanonFileIO.export_deanonymized_file(
                rtf_p,
                os.path.join(tmpdir, "nom"),
                [],
                lambda s, _p: s.replace("test", "essai"),
            )
            self.assertTrue(out_rtf.endswith("_nominatif.rtf.txt"))

            ini_p = os.path.join(tmpdir, "c.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[paths]\nroot_dir = .\ntranscriptions_dir = tr\naudit_report_file = aud/a.txt\n"
                )
            tr_dir = os.path.join(tmpdir, "tr", "2026-03", "Documents")
            os.makedirs(tr_dir)
            tr_file = os.path.join(tr_dir, "Camille_Dupont_note.txt")
            with open(tr_file, "w", encoding="utf-8") as f_t:
                f_t.write("Contenu brut\n")
            copier = UnmaskedTranscriptionCopier(
                PipelineConfig(ini_p), output_dir=os.path.join(tmpdir, "out")
            )
            self.assertEqual(copier.copy_from_targets([]), (0, 0))
            copied, missing = copier.copy_from_targets(
                ["2026-03/Documents/Camille_D._note.txt"]
            )
            self.assertEqual((copied, missing), (1, 0))
