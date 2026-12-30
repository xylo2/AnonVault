# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des modules core et tools pour renforcer la couverture métier."""

import os
import tempfile
import unittest
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.batch_writer import AnonymizedBatchWriter
from doc_anonymizer.comm_extractors import CommunicationExtractor
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.extraction_helpers import ExtractionFilterLoader
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from tools.generate_app_icon import AppIconGenerator
from tools.sync_contacts import ContactsSynchronizer


class TestCoreManagersAndToolsEdges(unittest.TestCase):
    """Couvre les branches métier non exécutées dans core et tools."""

    def test_anonymizer_batch_writer_audit_and_comm_extractor_guards(self) -> None:
        """Exerce anonymize_single_file, batch_writer, audit tiers et comm_extractors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\nsources_dir = src\ntranscriptions_dir = tr\n"
                    "results_dir = res\ncontacts_file = contacts.txt\n"
                    "manual_contacts_file = manual.txt\n"
                    "audit_report_file = aud/audit.txt\naudit_copy_file = aud/copy.txt\n"
                    "[anonymization]\nmax_batch_bytes = 50\nmax_batch_files = 1\n"
                    "[extraction]\nenable_audio = false\n"
                )
            with open(
                os.path.join(tmpdir, "prenoms.txt"), "w", encoding="utf-8"
            ) as f_p:
                f_p.write("camille\nsophie\nmarc\n")
            with open(
                os.path.join(tmpdir, "contacts.txt"), "w", encoding="utf-8"
            ) as f_c:
                f_c.write("Camille Dupont = Camille D.\n")

            cfg = PipelineConfig(ini_p)
            runner = DocumentAnonymizationRunner(cfg)
            self.assertTrue(runner.initialize())
            self.assertEqual(runner.current_chunk, [])
            self.assertEqual(runner.current_size, 0)
            self.assertFalse(
                runner.anonymize_single_file(os.path.join(tmpdir, "absent.txt"))
            )

            rules = ContactRulesLoader(cfg)
            rules.load_all()
            audit = AuditAndStateManager(cfg, rules)
            mapper = SourceMappingManager(cfg)
            writer = AnonymizedBatchWriter(cfg, audit, mapper)
            writer.add_block("Bloc 1 assez long pour depasser le seuil.\n", "k1.txt")
            writer.add_block("Bloc 2 declenchant le flush.\n", "k2.txt")
            writer.flush()
            self.assertEqual(audit.file_idx, 3)

            comm = CommunicationExtractor(cfg)
            self.assertIsNone(comm.audio_engine)
            self.assertIsNone(comm.whisper_model)
            txt_v, err_v = comm.extract_video(os.path.join(tmpdir, "video.mp4"))
            self.assertIsNone(txt_v)
            self.assertIn("désactivée", err_v or "")

    def test_extraction_helpers_and_tools_error_branches(self) -> None:
        """Exerce ExtractionFilterLoader, ContactsSynchronizer et AppIconGenerator."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[paths]\nroot_dir = .\ncontacts_file = c.txt\n")
            cfg = PipelineConfig(ini_p)
            loader = ExtractionFilterLoader(cfg)
            self.assertEqual(loader.normalize_any_phone("abc"), "")
            self.assertEqual(
                loader.normalize_any_phone("+44 20 7946 0958"), "+442079460958"
            )
            self.assertIsNone(loader.load_allowed_chat_names())
            self.assertIsNone(loader.load_allowed_chat_titles())
            self.assertTrue(loader.is_chat_file_allowed_by_whitelist("note.txt", None))

            ext_runner = DocumentExtractionRunner(cfg)
            self.assertEqual(ext_runner.load_tracking_set(""), set())
            tr_file = os.path.join(tmpdir, "track.txt")
            ext_runner.save_tracking_set(tr_file, {"a.txt"})
            self.assertEqual(len(ext_runner.load_tracking_set(tr_file)), 1)

            with self.assertRaises(FileNotFoundError):
                ContactsSynchronizer.merge_and_sync(
                    os.path.join(tmpdir, "absent.txt"), os.path.join(tmpdir, "dst.txt")
                )
            empty_src = os.path.join(tmpdir, "empty.txt")
            open(empty_src, "w", encoding="utf-8").close()
            with self.assertRaises(ValueError):
                ContactsSynchronizer.merge_and_sync(
                    empty_src, os.path.join(tmpdir, "dst.txt")
                )

            png_p, ico_p = AppIconGenerator.export_icons(
                output_dir=os.path.join(tmpdir, "icons")
            )
            self.assertTrue(os.path.isfile(png_p))
            self.assertTrue(os.path.isfile(ico_p))


if __name__ == "__main__":
    unittest.main()
