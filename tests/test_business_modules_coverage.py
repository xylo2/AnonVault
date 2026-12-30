# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier sur messageries, cache, Outlook et Pack Avocat."""

import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock
import pymupdf

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.comm_cache_index import CommunicationExtractionCache
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.doc_extractor_bridge import create_document_extractor
from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.extraction_runner import DocumentExtractionRunner


class TestBusinessModulesCoverage(unittest.TestCase):
    """Valide les scénarios critiques métier sans mocks artificiels."""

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
                f_v.write(
                    "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Alice>Note</v>\n"
                )
            with open(os.path.join(src_d, "fb.html"), "w", encoding="utf-8") as f_h:
                f_h.write(
                    "<html><head><title>Salon FB</title></head><body class='pam _3-95'>Ok</body></html>"
                )
            with open(
                os.path.join(src_d, "discord.json"), "w", encoding="utf-8"
            ) as f_d:
                json.dump(
                    {
                        "guild": {"name": "Serveur"},
                        "messages": [{"author": "Bob", "content": "Salut"}],
                    },
                    f_d,
                )
            with open(os.path.join(src_d, "tg.json"), "w", encoding="utf-8") as f_t:
                json.dump(
                    {
                        "id": 2,
                        "type": "personal_chat",
                        "name": "Canal TG",
                        "messages": [
                            {
                                "from": "Eve",
                                "date_unixtime": "1700000000",
                                "text": "Info",
                            }
                        ],
                    },
                    f_t,
                )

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

    def test_comm_cache_invalidation_and_strict_chat_whitelist_leak_guard(self) -> None:
        """Garantit l'invalidation du cache et zéro fuite hors liste blanche."""
        with tempfile.TemporaryDirectory(prefix="test_cache_leak_") as tmp_d:
            cache = CommunicationExtractionCache(tmp_d)
            sms_file: str = os.path.join(tmp_d, "sms.xml")
            with open(sms_file, "w", encoding="utf-8") as f_s:
                f_s.write("<smses><sms address='0600000001' body='Version 1'/></smses>")

            builds: list[int] = []
            v1 = cache.get_or_build(
                sms_file, "sms_xml", lambda: builds.append(1) or {"v": 1}
            )
            v1_cached = cache.get_or_build(
                sms_file, "sms_xml", lambda: builds.append(2) or {"v": 2}
            )
            self.assertEqual((v1, v1_cached, len(builds)), ({"v": 1}, {"v": 1}, 1))

            with open(sms_file, "w", encoding="utf-8") as f_s2:
                f_s2.write(
                    "<smses><sms address='0600000001' body='Version 2 modifiee'/></smses>"
                )
            v2 = cache.get_or_build(
                sms_file, "sms_xml", lambda: builds.append(3) or {"v": 2}
            )
            self.assertEqual((v2, len(builds)), ({"v": 2}, 2))

            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[paths]\nroot_dir = .\nsources_dir = input_documents\n"
                    "transcriptions_dir = extracted_texts\nresults_dir = anonymized_results\n"
                    "contacts_file = contacts/contacts.txt\n"
                )
            cfg = PipelineConfig(ini_p)
            os.makedirs(cfg.sources_dir, exist_ok=True)
            os.makedirs(os.path.dirname(cfg.contacts_file), exist_ok=True)
            with open(
                os.path.join(
                    os.path.dirname(cfg.contacts_file), "whitelist_contacts.json"
                ),
                "w",
                encoding="utf-8",
            ) as f_wc:
                json.dump(["Camille Dupont"], f_wc)
            with open(
                os.path.join(
                    os.path.dirname(cfg.contacts_file), "whitelist_chats.json"
                ),
                "w",
                encoding="utf-8",
            ) as f_wt:
                json.dump(["Dossier Important"], f_wt)

            kept_chat: str = os.path.join(cfg.sources_dir, "kept.json")
            with open(kept_chat, "w", encoding="utf-8") as f_k:
                json.dump(
                    {
                        "name": "Dossier Important",
                        "messages": [
                            {
                                "creator": {"name": "Camille Dupont"},
                                "created_date": "2024-06-01T10:00:00",
                                "text": "Preuve utile.",
                            },
                            {
                                "creator": {"name": "Intrus Externe"},
                                "created_date": "2024-06-01T10:05:00",
                                "text": "Message non autorise.",
                            },
                        ],
                    },
                    f_k,
                )
            excluded_chat: str = os.path.join(cfg.sources_dir, "ignored.json")
            with open(excluded_chat, "w", encoding="utf-8") as f_ex:
                json.dump(
                    {
                        "name": "Discussion Hors Sujet",
                        "messages": [
                            {
                                "creator": {"name": "Camille Dupont"},
                                "created_date": "2024-06-01T11:00:00",
                                "text": "Texte exclu.",
                            }
                        ],
                    },
                    f_ex,
                )

            runner = DocumentExtractionRunner(cfg)
            out_kept = runner.process_single_file(
                kept_chat, {}, set(), set(), set(), set(), set()
            )
            out_excl = runner.process_single_file(
                excluded_chat, {}, set(), set(), set(), set(), set()
            )
            self.assertEqual(len(out_kept), 1)
            self.assertEqual(out_excl, [])
            with open(next(iter(out_kept)), "r", encoding="utf-8") as f_res:
                extracted_body: str = f_res.read()
            self.assertIn("Preuve utile.", extracted_body)
            self.assertNotIn("Message non autorise.", extracted_body)

    def test_outlook_nested_pst_pdf_attachments_and_dossier_fallback(self) -> None:
        """Vérifie l'extraction PST avec PDF joint et le repli Pack Avocat."""
        pdf_doc = pymupdf.open()
        page = pdf_doc.new_page()
        page.insert_text(
            (72, 72),
            "Ordonnance medicale jointe a l email pour Camille Dupont (document complet).",
        )
        pdf_bytes: bytes = pdf_doc.tobytes()
        pdf_doc.close()

        class _FakePstAtt:
            name = "ordonnance_pst.pdf"
            size = len(pdf_bytes)

            def read_buffer(self, _sz: int) -> bytes:
                return pdf_bytes

        class _FakeSubMsg:
            sender_name = "Dr Valmont"
            transport_headers = "From: Dr Valmont <valmont@clinique.fr>\r\n"
            subject = "Compte rendu PST"
            delivery_time = "2024-08-12 10:00:00"
            plain_text_body = ""
            html_body = b"<p>Veuillez trouver le certificat medical.</p>"
            number_of_attachments = 1

            def get_attachment(self, _idx: int) -> _FakePstAtt:
                return _FakePstAtt()

        class _FakeChildFolder:
            number_of_sub_messages = 1
            number_of_sub_folders = 0

            def get_sub_message(self, _idx: int) -> _FakeSubMsg:
                return _FakeSubMsg()

        class _FakeRootFolder:
            number_of_sub_messages = 0
            number_of_sub_folders = 1

            def get_sub_folder(self, _idx: int) -> _FakeChildFolder:
                return _FakeChildFolder()

        class _FakePst:
            def open(self, _p: str) -> None:
                pass

            def get_root_folder(self) -> _FakeRootFolder:
                return _FakeRootFolder()

            def close(self) -> None:
                pass

        with tempfile.TemporaryDirectory(prefix="test_dossier_fb_") as tmp_d:
            pst_p: str = os.path.join(tmp_d, "archive.pst")
            with open(pst_p, "wb") as f_p:
                f_p.write(b"pst")
            ext = create_document_extractor(enable_ocr=False)
            with mock.patch.dict(
                sys.modules, {"pypff": types.SimpleNamespace(file=_FakePst)}
            ):
                res_pst = ext.extract_file(pst_p)
            self.assertEqual(next(iter(res_pst.documents)).period, "2024-08")
            joined: str = next(iter(res_pst.documents)).content
            self.assertIn("Veuillez trouver le certificat medical.", joined)
            self.assertIn("Ordonnance medicale jointe", joined)

            res_d: str = os.path.join(tmp_d, "results")
            lot_d: str = os.path.join(res_d, "batch_01")
            os.makedirs(lot_d, exist_ok=True)
            with open(
                os.path.join(lot_d, "part_001.txt"), "w", encoding="utf-8"
            ) as f_l:
                f_l.write(
                    "====================\nDOCUMENT : 2024-07_Note.txt\n====================\nContenu.\n"
                )
            exporter = LawyerDossierExporter(
                results_dir=res_d,
                export_dir=os.path.join(tmp_d, "pack"),
                transcriptions_dir=os.path.join(tmp_d, "absent_trans"),
            )
            count, _ = exporter.export_lawyer_pack()
            self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
