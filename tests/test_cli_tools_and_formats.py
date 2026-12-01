# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests consolidés des outils CLI, de la restitution ODT/RTF et des utilitaires."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.core_utils import SharedCoreUtils
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.manual_contacts_importer import AuditManualContactsImporter
from doc_anonymizer.power_manager import SystemSleepInhibitor
from tools.complete_manual_contacts import ManualContactsAutoCompleter
from tools.copy_unmasked_transcriptions import UnmaskedTranscriptionCopier
from tools.generate_pdf_guide import MarkdownPdfConverter
from tools.restore_transcription_names import TranscriptionNameRestorer
from tools.sync_contacts import ContactsSynchronizer


class TestCliToolsAndFormats(unittest.TestCase):
    """Couvre les outils CLI, DeanonFileIO (ODT/RTF), la reprise d'état et power_manager."""

    def test_deanon_odt_rtf_and_cli_tools_end_to_end(self) -> None:
        from odf.opendocument import OpenDocumentText
        from odf.text import P as OdfP

        with tempfile.TemporaryDirectory(prefix="test_cli_fmt_") as tmp_d:
            odt_p: str = os.path.join(tmp_d, "compte_rendu.odt")
            doc = OpenDocumentText()
            doc.text.addElement(OdfP(text="Compte rendu de Camille D. au CHU."))
            doc.save(odt_p)
            out_dir: str = os.path.join(tmp_d, "nominatif")
            rep_fn = lambda s, _p: s.replace("Camille D.", "Camille Dupont")
            with open(DeanonFileIO.export_deanonymized_file(odt_p, out_dir, [], rep_fn), encoding="utf-8") as f_o:
                self.assertIn("Camille Dupont", f_o.read())
            rtf_p: str = os.path.join(tmp_d, "synthese.rtf")
            with open(rtf_p, "w", encoding="utf-8") as f_r:
                f_r.write("{\\rtf1\\ansi Note pour Camille D.}")
            with open(DeanonFileIO.export_deanonymized_file(rtf_p, out_dir, [], rep_fn), encoding="utf-8") as f_rf:
                self.assertIn("Camille Dupont", f_rf.read())

            prenoms_p: str = os.path.join(tmp_d, "prenoms.txt")
            with open(prenoms_p, "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\njean\n")
            locs_p: str = os.path.join(tmp_d, "villes.txt")
            with open(locs_p, "w", encoding="utf-8") as f_l:
                f_l.write("Caen\nHérouville-Saint-Clair\n")
            self.assertIn("camille", SharedCoreUtils.load_first_names_set(prenoms_p))
            self.assertIn("caen", SharedCoreUtils.load_locations_set(locs_p))
            self.assertEqual(SharedCoreUtils.normalize_compact_text("  A,  B! "), "a b")

            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\nsources_dir = input_documents\ntranscriptions_dir = extracted_texts\nresults_dir = anonymized_results\ncontacts_file = contacts.txt\nmanual_contacts_file = manual_contacts.txt\naudit_report_file = audits/audit.txt\n")
            cfg = PipelineConfig(ini_p)
            os.makedirs(cfg.sources_dir, exist_ok=True)
            with open(cfg.contacts_file, "w", encoding="utf-8") as f_c:
                f_c.write("06 11 22 33 44 = Camille D.\n")
            with open(os.path.join(cfg.sources_dir, "2024-09-10_06 11 22 33 44.pdf"), "wb") as f_s:
                f_s.write(b"%PDF-1.4")
            old_sub: str = os.path.join(cfg.transcriptions_dir, "Date_Inconnue", "PDF")
            os.makedirs(old_sub, exist_ok=True)
            with open(os.path.join(old_sub, "2024-09-10_Camille D.txt"), "w", encoding="utf-8") as f_m:
                f_m.write("Contenu du PDF de Camille Dupont.\n")
            self.assertEqual(TranscriptionNameRestorer(cfg, dry_run=False).run(), 1)
            with open(cfg.manual_contacts_file, "w", encoding="utf-8") as f_man:
                f_man.write("Dupont Jean = \ncontact.test@exemple.fr = \n06 11 22 33 44 = \n")
            self.assertEqual(ManualContactsAutoCompleter(cfg, dry_run=False).process(), (3, 3))
            ContactsSynchronizer.merge_and_sync(cfg.contacts_file, os.path.join(tmp_d, "synced", "contacts.txt"))
            pdf_files = os.listdir(os.path.join(cfg.transcriptions_dir, "2024-09", "PDF"))
            self.assertEqual(len(pdf_files), 1)
            first_pdf: str = next(iter(pdf_files))
            UnmaskedTranscriptionCopier(cfg, output_dir=os.path.join(tmp_d, "out_raw")).copy_from_targets([f"2024-09/PDF/{first_pdf}"])
    def test_state_resume_pdf_guide_and_power_manager(self) -> None:
        tmp_dir: str = tempfile.mkdtemp(prefix="test_resume_pdf_")
        try:
            with open(os.path.join(tmp_dir, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("jean\npaul\n")
            with open(os.path.join(tmp_dir, "contacts.txt"), "w", encoding="utf-8") as f_c:
                f_c.write("Jean Dupont = Jean D.\n")
            ini_p: str = os.path.join(tmp_dir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\ntranscriptions_dir = transcriptions\nresults_dir = results\ncontacts_file = contacts.txt\nmanual_contacts_file = manual.txt\naudit_report_file = audits/audit.txt\naudit_copy_file = audits/copy.txt\n")
            trans_sub: str = os.path.join(tmp_dir, "transcriptions", "2024-10", "Documents")
            os.makedirs(trans_sub, exist_ok=True)
            with open(os.path.join(trans_sub, "doc1.txt"), "w", encoding="utf-8") as f1:
                f1.write("Note de Jean Dupont.\n")
            cfg = PipelineConfig(ini_p)
            r1 = DocumentAnonymizationRunner(cfg)
            r1.run()
            self.assertEqual(r1.audit.file_idx, 2)
            with open(os.path.join(trans_sub, "doc2.txt"), "w", encoding="utf-8") as f2:
                f2.write("Seconde note de Jean Dupont.\n")
            r2 = DocumentAnonymizationRunner(cfg)
            r2.run()
            self.assertEqual(r2.audit.file_idx, 3)

            rules = ContactRulesLoader(cfg)
            rules.load_all()
            self.assertIsNotNone(AuditManualContactsImporter(cfg, rules, min_occurrences=3))

            fence: str = chr(96) * 3
            md_p: str = os.path.join(tmp_dir, "guide.md")
            pdf_p: str = os.path.join(tmp_dir, "guide.pdf")
            with open(md_p, "w", encoding="utf-8") as f_md:
                f_md.write(f"# Titre 1\n- Puce 1\n1. Étape 1\n{fence}python\nx = 1\n{fence}\n")
            MarkdownPdfConverter.convert(md_path=md_p, pdf_path=pdf_p, footer_label="DocTest")
            self.assertTrue(os.path.exists(pdf_p))

            fake_k32 = MagicMock()
            fake_k32.SetThreadExecutionState.side_effect = [0, 1]
            with patch.object(os, "name", "nt"), patch("ctypes.windll", create=True) as mock_w:
                mock_w.kernel32 = fake_k32
                self.assertEqual(SystemSleepInhibitor(enabled=True, refresh_interval=10.0)._apply_windows_state(), 1)
                SharedCoreUtils.prevent_sleep(True)
                SharedCoreUtils.prevent_sleep(False)
            self.assertEqual(SharedCoreUtils.normalize_token("  Été! "), "ete")
            self.assertEqual(SharedCoreUtils.normalize_fr_phone("+33 6 12 34 56 78"), "0612345678")
            self.assertEqual(SharedCoreUtils.normalize_email_alias("User+Tag@Ex.FR"), "user@ex.fr")
            self.assertEqual(SharedCoreUtils.normalize_identifier("06 12 34 56 78"), "0612345678")
            self.assertTrue(SharedCoreUtils.resolve_config_path("x.ini", ROOT_DIR).endswith("x.ini"))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
