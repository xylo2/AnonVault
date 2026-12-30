# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier pour le rapprochement phonétique, la restitution DOCX et les outils CLI."""

import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import zipfile

import docx
from text_anonymizer import ContactRulesLoader

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from text_anonymizer.residual_scanner import ResidualNameScanner
from doc_anonymizer.text_utils import DocumentTextUtils
from doc_anonymizer.workflow_navigator import WorkflowNavigator
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsDialog
from doc_anonymizer.workspace_step1_scanner import WorkspaceStep1Scanner
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app
from tests_runner import parse_failed_tests_arg
import tools.complete_manual_contacts as cmc
import tools.generate_pdf_guide as gpg
import tools.install_desktop_shortcut as ids
import tools.restore_transcription_names as rtn
import tools.sync_contacts as sc


class TestResidualFuzzyAndCliTools(unittest.TestCase):
    """Vérifie le rapprochement phonétique, la restitution DOCX et les outils CLI."""

    def test_fuzzy_surname_match_and_docx_deanonymization(self) -> None:
        """Vérifie la suggestion d'alias sur faute OCR et la restitution dans un .docx."""
        with tempfile.TemporaryDirectory(prefix="test_phon_docx_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n"
                )
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\nsophie\n")
            with open(
                os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8"
            ) as f_c:
                f_c.write("Camille Valmont = Camille V.\n")
            cfg = PipelineConfig(ini_p)
            rules = ContactRulesLoader(cfg)
            rules.load_all()
            scanner = ResidualNameScanner(cfg, rules)
            self.assertEqual(
                scanner.suggest_alias_from_fuzzy_last_name("Camille Valmon"),
                ("Camille V.", "Valmont"),
            )
            docx_p: str = os.path.join(tmp_d, "retour.docx")
            doc = docx.Document()
            doc.add_paragraph("Bonjour Camille D.")
            doc.save(docx_p)
            exp_docx: str = DeanonFileIO.export_deanonymized_file(
                docx_p,
                os.path.join(tmp_d, "nom"),
                [],
                lambda s, _p: s.replace("Camille D.", "Camille Dupont"),
            )
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))

    def test_html_vtt_table_identifiers_and_workspace_settings(self) -> None:
        """Vérifie le nettoyage HTML/VTT, le dédoublonnage d'identifiants et la modale."""
        raw_html: str = '<p style="color:red">@Camille (camille@exemple.invalid)</p>'
        self.assertIn(
            "@Camille (camille@exemple.invalid)",
            DocumentTextUtils.html_to_plain_text(raw_html),
        )
        vtt_raw: str = (
            "WEBVTT\n\n1\n01:05.200 --> 01:09.000\n<v Marc L.>Bonjour à tous</v>\n"
        )
        self.assertIn(
            "[00:01:05] Marc L. : Bonjour à tous",
            DocumentTextUtils.parse_teams_vtt_content(vtt_raw),
        )
        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
            ["0600000001", "+33 6 00 00 00 01", "test1@exemple.invalid", ""]
        )
        self.assertEqual(
            (phones_s, emails_s), ("06 00 00 00 01", "test1@exemple.invalid")
        )
        with tempfile.TemporaryDirectory(prefix="test_ws_dlg_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[anonymization]\n")
            zip_p: str = os.path.join(tmp_d, "archive.zip")
            with zipfile.ZipFile(zip_p, "w") as zf:
                zf.writestr("a.txt", "test")
            self.assertEqual(
                WorkspaceStep1Scanner.detect_zip_files(
                    {"workspace_root": tmp_d, "sources_dir": tmp_d}
                ),
                [zip_p],
            )
            self.assertEqual(
                AuditReviewService.load_dashboard_stats({"results_dir": ""}), {}
            )
            loader = DeanonCatalogLoader({"workspace_root": tmp_d})
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertIn("anon.txt", loader.doc_ref_to_candidates)
            self.assertIn(
                "documents",
                WorkflowNavigator(tmp_d, tmp_d).get_cached_summary()["active_steps"],
            )
            saved_calls: list[int] = []
            try:
                root = acquire_shared_gui_app(tmp_d)
            except tk.TclError as exc:
                self.skipTest(f"Environnement headless : {exc}")
            try:
                dlg = WorkspaceSettingsDialog(
                    root, ini_p, on_saved=lambda: saved_calls.append(1)
                )
                dlg._save()
                self.assertEqual(saved_calls, [1])
            finally:
                release_shared_gui_app(root)

    def test_cli_tools_and_check_rules_entrypoints(self) -> None:
        """Vérifie les points d'entrée CLI des utilitaires et de check_code_rules."""
        from tests_runner import check_directory_rules

        self.assertIsInstance(
            check_directory_rules(os.path.join(ROOT_DIR, "doc_anonymizer")), list
        )
        self.assertEqual(
            parse_failed_tests_arg('["test_demo (tests.test_mod.Suite)"]'),
            ["tests.test_mod.Suite.test_demo"],
        )
        with tempfile.TemporaryDirectory(prefix="test_cli_tools_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            src_c, dst_c, man_c = [
                os.path.join(tmp_d, n) for n in ("src.txt", "out/c.txt", "out/m.txt")
            ]
            with open(src_c, "w", encoding="utf-8") as f_sc:
                f_sc.write("Utilisateur_A = Utilisateur A.\n")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[paths]\nroot_dir = .\ncontacts_file = out/c.txt\nmanual_contacts_file = out/m.txt\ntranscriptions_dir = tr\naudit_report_file = aud/a.txt\n"
                )
            with patch.object(
                sys, "argv", ["sync_contacts.py", "-s", src_c, "-d", dst_c, "-m", man_c]
            ):
                sc.main()
            self.assertTrue(os.path.isfile(dst_c))
            with patch.object(
                sys, "argv", ["complete_manual_contacts.py", "-c", ini_p]
            ):
                cmc.main()
            self.assertTrue(os.path.isfile(man_c))
            md_p, pdf_p = os.path.join(tmp_d, "g.md"), os.path.join(tmp_d, "g.pdf")
            with open(md_p, "w", encoding="utf-8") as f_md:
                f_md.write("# Guide\n")
            with patch.object(
                sys, "argv", ["generate_pdf_guide.py", md_p, "-o", pdf_p]
            ):
                gpg.main()
            self.assertTrue(os.path.isfile(pdf_p))
            with patch.object(
                sys, "argv", ["restore_transcription_names.py", "-c", ini_p]
            ):
                rtn.main()
            self.assertFalse(os.path.exists(os.path.join(tmp_d, "tr")))
            with (
                patch(
                    "tools.install_desktop_shortcut.create_windows_shortcut",
                    return_value="ok.lnk",
                ),
                patch(
                    "tools.install_desktop_shortcut.create_linux_desktop_entry",
                    return_value="ok.desktop",
                ),
            ):
                self.assertEqual(ids.main(), 0)
