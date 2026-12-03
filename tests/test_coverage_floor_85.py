# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires complémentaires pour le plancher de couverture à 85 %."""

import os
import runpy
import sys
import tempfile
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
from doc_anonymizer.residual_name_scanner import ResidualNameScanner
from doc_anonymizer.workflow_navigator import WorkflowNavigator
from doc_anonymizer.workspace_step1_scanner import WorkspaceStep1Scanner
from tests_runner import parse_failed_tests_arg


class TestResidualScannerAndDeanonIO(unittest.TestCase):
    """Vérifie le rapprochement phonétique, la restitution DOCX et le navigateur."""

    def test_fuzzy_surname_suggestion_and_docx_deanon(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_phon_scan_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n")
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\nsophie\n")
            with open(os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8") as f_c:
                f_c.write("Camille Valmont = Camille V.\n")
            cfg = PipelineConfig(ini_p)
            rules = ContactRulesLoader(cfg)
            rules.load_all()
            scanner = ResidualNameScanner(cfg, rules)
            self.assertEqual(scanner.suggest_alias_from_fuzzy_last_name("Camille Valmon"), ("Camille V.", "Valmont"))
            docx_p: str = os.path.join(tmp_d, "retour.docx")
            doc = docx.Document()
            doc.add_paragraph("Bonjour Camille D.")
            doc.save(docx_p)
            exp_docx: str = DeanonFileIO.export_deanonymized_file(docx_p, os.path.join(tmp_d, "nom"), [], lambda s, _p: s.replace("Camille D.", "Camille Dupont"))
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))
            zip_p: str = os.path.join(tmp_d, "archive.zip")
            with zipfile.ZipFile(zip_p, "w") as zf:
                zf.writestr("a.txt", "test")
            self.assertEqual(WorkspaceStep1Scanner.detect_zip_files({"workspace_root": tmp_d, "sources_dir": tmp_d}), [zip_p])
            empty_p = {"results_dir": "", "audit_copy_file": "", "audit_report_file": "", "contacts_file": "", "manual_contacts_file": "", "mapping_file": ""}
            self.assertEqual(AuditReviewService.load_dashboard_stats(empty_p), {})
            loader = DeanonCatalogLoader({"workspace_root": tmp_d})
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertIn("anon.txt", loader.doc_ref_to_candidates)
            self.assertIn("documents", WorkflowNavigator(tmp_d, tmp_d).get_cached_summary()["active_steps"])
            ccr_path: str = os.path.join(ROOT_DIR, "tools", "check_code_rules.py")
            with patch.object(sys, "argv", [ccr_path]), self.assertRaises(SystemExit) as cm:
                runpy.run_path(ccr_path, run_name="__main__")
            self.assertEqual(cm.exception.code, 0)
            self.assertEqual(parse_failed_tests_arg("tests.test_cleanup_duplicate_dir"), ["tests.test_cleanup_duplicate_dir"])
