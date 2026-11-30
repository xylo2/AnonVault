# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier ciblés sur messageries, Outlook, Pack Avocat et désanonymisation."""

import json
import os
import sys
import tempfile
import types
import unittest
import pymupdf

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.office_extractors import OfficeAndDocumentExtractor
from doc_anonymizer.outlook_extractor import OutlookArchiveExtractor


class TestBusinessModulesCoverage(unittest.TestCase):
    """Couvre les scénarios métier de ChatFilterManager, Outlook, Export et Catalogue."""

    def test_chat_filter_multiplatform_and_whitelist_filtering(self) -> None:
        """Vérifie le classement et le filtrage Discord, Telegram, VTT et HTML."""
        with tempfile.TemporaryDirectory(prefix="test_chat_biz_") as tmp_d:
            src_d: str = os.path.join(tmp_d, "input_documents")
            c_d: str = os.path.join(tmp_d, "contacts")
            os.makedirs(src_d, exist_ok=True)
            os.makedirs(c_d, exist_ok=True)
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[paths]\nroot_dir = .\n")

            with open(os.path.join(src_d, "reunion.vtt"), "w", encoding="utf-8") as f_v:
                f_v.write("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Alice>Note</v>\n")
            with open(os.path.join(src_d, "fb.html"), "w", encoding="utf-8") as f_h:
                f_h.write("<html><head><title>Salon FB</title></head><body class='pam _3-95'>Ok</body></html>")
            with open(os.path.join(src_d, "discord.json"), "w", encoding="utf-8") as f_d:
                json.dump({"guild": {"name": "Serveur"}, "messages": [{"author": "Bob", "content": "Salut"}]}, f_d)
            with open(os.path.join(src_d, "tg.json"), "w", encoding="utf-8") as f_t:
                json.dump({"id": 2, "type": "personal_chat", "name": "Canal TG", "messages": [{"from": "Eve", "date_unixtime": "1700000000", "text": "Info"}]}, f_t)

            paths = {
                "workspace_root": tmp_d,
                "sources_dir": src_d,
                "contacts_dir": c_d,
                "input_contacts_dir": c_d,
                "mapping_file": os.path.join(c_d, "mapping.json"),
                "contacts_file": os.path.join(c_d, "contacts.txt"),
                "selected_extraction_contacts_file": os.path.join(c_d, "sel.txt"),
            }
            mgr = ChatFilterManager(paths, ContactCatalogImporter(paths, ini_p))
            self.assertEqual(mgr.organize_chat_exports(move=True), 4)
            items = mgr.load_conversation_filter_items()
            self.assertEqual(len(items), 4)
            self.assertEqual(mgr.save_conversation_selection(items[:2]), 2)
            reloaded = mgr.build_chat_filter_items()
            self.assertEqual(sum(1 for x in reloaded if x["selected"]), 2)
    def test_outlook_html_pdf_attachments_and_dossier_fallback(self) -> None:
        """Vérifie Outlook HTML/PDF joints, repli Pack Avocat et DeanonCatalogLoader."""
        from unittest import mock

        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text(
            (72, 72),
            "Ordonnance medicale jointe a l email pour Camille Dupont (document complet).",
        )
        pdf_bytes: bytes = pdf_doc.tobytes()
        pdf_doc.close()

        class _FakeAtt:
            longFilename = "ordonnance.pdf"
            shortFilename = "ord.pdf"
            data = pdf_bytes

        class _FakeMsg:
            def __init__(self, _p: str) -> None:
                self.sender = "Dr Valmont <valmont@clinique.fr>"
                self.to = "Camille Dupont <camille@perso.fr>"
                self.cc = ""
                self.subject = "Ordonnance"
                self.date = "2024-08-12 10:00:00"
                self.body = ""
                self.htmlBody = b"<p>Veuillez trouver le certificat medical.</p>"
                self.attachments = [_FakeAtt()]

            def close(self) -> None:
                pass

        off = OfficeAndDocumentExtractor(enable_ocr=False)
        out_ext = OutlookArchiveExtractor(off)
        disc: set[str] = set()
        with mock.patch.dict(
            sys.modules, {"extract_msg": types.SimpleNamespace(Message=_FakeMsg)}
        ):
            by_m, err = out_ext.extract_msg("msg.msg", set(), disc)
        self.assertIsNone(err)
        self.assertIn("2024-08", by_m)
        joined: str = "\n".join(by_m["2024-08"])
        self.assertIn("Veuillez trouver le certificat medical.", joined)
        self.assertIn("Ordonnance medicale jointe", joined)

        with tempfile.TemporaryDirectory(prefix="test_dossier_fb_") as tmp_d:
            res_d: str = os.path.join(tmp_d, "results")
            lot_d: str = os.path.join(res_d, "batch_01")
            os.makedirs(lot_d, exist_ok=True)
            with open(os.path.join(lot_d, "part_001.txt"), "w", encoding="utf-8") as f_l:
                f_l.write(
                    "====================\n"
                    "DOCUMENT : 2024-07_Note_Synthese.txt\n"
                    "====================\n"
                    "Contenu de la pièce de synthèse.\n"
                )
            exporter = LawyerDossierExporter(
                results_dir=res_d,
                export_dir=os.path.join(tmp_d, "pack"),
                transcriptions_dir=os.path.join(tmp_d, "absent_trans"),
            )
            count, _ = exporter.export_lawyer_pack()
            self.assertEqual(count, 1)

            audits_d: str = os.path.join(tmp_d, "audits")
            os.makedirs(audits_d, exist_ok=True)
            map_f: str = os.path.join(audits_d, "source_files_mapping.json")
            with open(map_f, "w", encoding="utf-8") as f_m:
                json.dump(
                    {
                        "files": {
                            "extracted_texts/2024-07/Camille_D.txt": {
                                "extracted_file": os.path.join(tmp_d, "extracted_texts", "2024-07", "Camille_Dupont.txt"),
                                "original_source_file": os.path.join(tmp_d, "input_documents", "Camille_Dupont.pdf"),
                            }
                        }
                    },
                    f_m,
                )
            cat = DeanonCatalogLoader(
                {
                    "workspace_root": tmp_d,
                    "audit_report_file": os.path.join(audits_d, "audit.txt"),
                }
            )
            cat.load_all()
            self.assertTrue(len(cat.doc_ref_to_candidates) >= 1)


if __name__ == "__main__":
    unittest.main()
