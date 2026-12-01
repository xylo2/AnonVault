# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Couvre les branches utilitaires d'audit, cache et deanon pour maintenir >= 85 %."""

import os
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch
from common.core_utils import SharedCoreUtils
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.comm_cache_index import CommunicationExtractionCache
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader


class TestCoverageFloor85(unittest.TestCase):
    """Couvre les chemins secondaires de cache, audit, règles et catalogue."""

    def test_audit_review_cache_rules_and_catalog_branches(self) -> None:
        ccr_path: str = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools", "check_code_rules.py"))
        with patch.object(sys, "argv", [ccr_path]):
            with self.assertRaises(SystemExit) as cm:
                runpy.run_path(ccr_path, run_name="__main__")
            self.assertEqual(cm.exception.code, 0)
        with tempfile.TemporaryDirectory(prefix="test_floor85_") as tmp_d:
            self.assertEqual(SharedCoreUtils.format_duration(119.99), "2 min 0s")
            self.assertEqual(SharedCoreUtils.normalize_identifier("  "), "")
            paths = {
                "workspace_root": tmp_d,
                "results_dir": os.path.join(tmp_d, "results"),
                "transcriptions_dir": os.path.join(tmp_d, "trans"),
                "audit_copy_file": os.path.join(tmp_d, "audits", "copy.txt"),
                "audit_report_file": os.path.join(tmp_d, "audits", "report.txt"),
                "manual_contacts_file": os.path.join(tmp_d, "contacts", "manual.txt"),
                "excluded_words_file": os.path.join(tmp_d, "contacts", "excl.txt"),
                "mapping_file": os.path.join(tmp_d, "contacts", "map.json"),
            }
            self.assertEqual(AuditReviewService.load_dashboard_stats(paths), {})
            self.assertEqual(AuditReviewService.load_audit_candidates(paths), [])
            self.assertEqual(AuditReviewService.load_audit_occurrences(paths, "X"), [])
            os.makedirs(paths["transcriptions_dir"], exist_ok=True)
            with open(os.path.join(paths["transcriptions_dir"], "a.txt"), "w", encoding="utf-8") as f_t:
                f_t.write("Passage avec Marc Valmont ici.\n")
            self.assertEqual(len(AuditReviewService.load_audit_occurrences(paths, "Marc Valmont")), 1)
            self.assertEqual(AuditReviewService.resolve_ai_selected_extracted_files(paths, "a.txt"), {os.path.normpath(os.path.join(paths["transcriptions_dir"], "a.txt"))})
            cache = CommunicationExtractionCache(os.path.join(tmp_d, "audits"))
            self.assertEqual(cache.get_or_build(os.path.join(tmp_d, "absent.xml"), "sms", lambda: {"ok": 1}), {"ok": 1})
            loader = DeanonCatalogLoader(paths)
            self.assertTrue(DeanonCatalogLoader.is_coordinate_value("0612345678"))
            self.assertFalse(DeanonCatalogLoader.is_valid_person_alias("abc"))
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertIn("anon.txt", loader.doc_ref_to_candidates)


if __name__ == "__main__":
    unittest.main()
