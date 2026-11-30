# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests fonctionnels sur les formats ODT/RTF et les outils CLI du projet."""

import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.office_extractors import OfficeAndDocumentExtractor
from tools.complete_manual_contacts import ManualContactsAutoCompleter
from tools.copy_unmasked_transcriptions import UnmaskedTranscriptionCopier
from tools.restore_transcription_names import TranscriptionNameRestorer
from tools.sync_contacts import ContactsSynchronizer


class TestToolsAndFormatsFunctional(unittest.TestCase):
    """Teste fonctionnellement ODT/RTF, restauration de noms, complétion et sync."""

    def test_odt_extraction_and_deanon_file_io_odt_rtf(self) -> None:
        """Vérifie l'extraction ODT et la restitution nominative sur .odt et .rtf."""
        from odf.opendocument import OpenDocumentText
        from odf.text import P as OdfP

        with tempfile.TemporaryDirectory(prefix="test_odt_func_") as tmp_d:
            odt_path: str = os.path.join(tmp_d, "compte_rendu.odt")
            doc = OpenDocumentText()
            doc.text.addElement(OdfP(text="Compte rendu de Camille D. au CHU."))
            doc.save(odt_path)

            ext = OfficeAndDocumentExtractor(enable_ocr=False)
            txt_ext, err_ext = ext.extract_odt(odt_path)
            self.assertIsNone(err_ext)
            self.assertIn("Camille D.", txt_ext or "")

            out_dir: str = os.path.join(tmp_d, "nominatif")
            rep_fn = lambda s, _p: s.replace("Camille D.", "Camille Dupont")
            exported_odt: str = DeanonFileIO.export_deanonymized_file(
                odt_path, out_dir, [], rep_fn
            )
            self.assertTrue(os.path.isfile(exported_odt))
            with open(exported_odt, "r", encoding="utf-8") as f_o:
                self.assertIn("Camille Dupont", f_o.read())

            rtf_path: str = os.path.join(tmp_d, "synthese.rtf")
            with open(rtf_path, "w", encoding="utf-8") as f_r:
                f_r.write("{\\rtf1\\ansi Note pour Camille D.}")
            exported_rtf: str = DeanonFileIO.export_deanonymized_file(
                rtf_path, out_dir, [], rep_fn
            )
            with open(exported_rtf, "r", encoding="utf-8") as f_rf:
                self.assertIn("Camille Dupont", f_rf.read())
    def test_restore_names_sync_contacts_and_manual_completer_cli(self) -> None:
        """Vérifie TranscriptionNameRestorer, ContactsSynchronizer et ManualContactsAutoCompleter."""
        with tempfile.TemporaryDirectory(prefix="test_tools_func_") as tmp_d:
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\n")
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\nsources_dir = input_documents\n"
                    "transcriptions_dir = extracted_texts\nresults_dir = anonymized_results\n"
                    "contacts_file = contacts.txt\nmanual_contacts_file = manual_contacts.txt\n"
                    "audit_report_file = audits/audit.txt\n"
                )
            cfg = PipelineConfig(ini_p)
            os.makedirs(cfg.sources_dir, exist_ok=True)
            with open(cfg.contacts_file, "w", encoding="utf-8") as f_c:
                f_c.write("06 11 22 33 44 = Camille D.\n")

            raw_src: str = os.path.join(cfg.sources_dir, "2024-09-10_06 11 22 33 44.pdf")
            with open(raw_src, "wb") as f_s:
                f_s.write(b"%PDF-1.4")

            old_sub: str = os.path.join(cfg.transcriptions_dir, "Date_Inconnue", "PDF")
            os.makedirs(old_sub, exist_ok=True)
            masked_txt: str = os.path.join(old_sub, "2024-09-10_Camille D.txt")
            with open(masked_txt, "w", encoding="utf-8") as f_m:
                f_m.write("Contenu du PDF de Camille Dupont.\n")

            restorer = TranscriptionNameRestorer(cfg, dry_run=False)
            self.assertEqual(restorer.run(), 1)
            expected_txt: str = os.path.join(
                cfg.transcriptions_dir, "2024-09", "PDF", "2024-09-10_06 11 22 33 44.txt"
            )
            self.assertTrue(os.path.isfile(expected_txt))

            with open(cfg.manual_contacts_file, "w", encoding="utf-8") as f_man:
                f_man.write("Marc Lefevre = \n")
            ManualContactsAutoCompleter(cfg, dry_run=True).process()
            with open(cfg.manual_contacts_file, "r", encoding="utf-8") as f_man_check:
                self.assertEqual(f_man_check.read().strip(), "Marc Lefevre =")

            dst_sync: str = os.path.join(tmp_d, "synced", "contacts.txt")
            ContactsSynchronizer.merge_and_sync(cfg.contacts_file, dst_sync)
            ContactsSynchronizer.merge_and_sync(dst_sync, dst_sync)
            with self.assertRaises(FileNotFoundError):
                ContactsSynchronizer.merge_and_sync(os.path.join(tmp_d, "absent.txt"), dst_sync)

            copier = UnmaskedTranscriptionCopier(cfg, output_dir=os.path.join(tmp_d, "out_raw"))
            copied, missing = copier.copy_from_targets(["2024-09/PDF/2024-09-10_Camille D..txt"])
            self.assertEqual((copied, missing), (1, 0))


if __name__ == "__main__":
    unittest.main()
