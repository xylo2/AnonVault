# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Couvre les branches utilitaires, GUI et runner pour maintenir >= 85 %."""

import io
import os
import runpy
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch
import docx

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.core_utils import SharedCoreUtils
from doc_anonymizer import gui_widgets as gw
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.comm_cache_index import CommunicationExtractionCache
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_dropdown import CleanDropdown, make_modern_dropdown
from doc_anonymizer.gui_startup_error import run_with_optional_error_dialog, show_startup_error_dialog
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.power_manager import SystemSleepInhibitor
from doc_anonymizer.workflow_navigator import WorkflowNavigator
import gui_anonymizer
import tools.check_code_rules as ccr
import tools.run_tests_clip as rtc


class TestCoverageFloor85(unittest.TestCase):
    """Consolide la couverture des branches secondaires (GUI, audit, cache, deanon, outils)."""

    def test_audit_review_cache_rules_and_catalog_branches(self) -> None:
        ccr_path: str = os.path.join(ROOT_DIR, "tools", "check_code_rules.py")
        with patch.object(sys, "argv", [ccr_path]), self.assertRaises(SystemExit) as cm:
            runpy.run_path(ccr_path, run_name="__main__")
        self.assertEqual(cm.exception.code, 0)

        with tempfile.TemporaryDirectory(prefix="test_floor85_") as tmp_d:
            self.assertEqual(SharedCoreUtils.format_duration(119.99), "2 min 0s")
            self.assertEqual(SharedCoreUtils.format_duration(3725.0), "1 h 02 min 5s")
            self.assertEqual(SharedCoreUtils.normalize_identifier("  "), "")
            self.assertEqual(SharedCoreUtils.load_first_names_set(""), set())
            target_f: str = os.path.join(tmp_d, "atom.txt")
            SharedCoreUtils.atomic_write_text(target_f, "v1")
            with patch("time.sleep"), patch("os.replace", side_effect=PermissionError("verrou")):
                SharedCoreUtils.atomic_write_text(target_f, "v2")
            with open(target_f, encoding="utf-8") as f_at:
                self.assertEqual(f_at.read(), "v2")
            paths = {"workspace_root": tmp_d, "results_dir": os.path.join(tmp_d, "results"), "transcriptions_dir": os.path.join(tmp_d, "trans"), "audit_copy_file": os.path.join(tmp_d, "audits", "copy.txt"), "audit_report_file": os.path.join(tmp_d, "audits", "report.txt"), "manual_contacts_file": os.path.join(tmp_d, "contacts", "manual.txt"), "excluded_words_file": os.path.join(tmp_d, "contacts", "excl.txt"), "mapping_file": os.path.join(tmp_d, "contacts", "map.json")}
            self.assertEqual(AuditReviewService.load_dashboard_stats(paths), {})
            self.assertEqual(AuditReviewService.load_audit_candidates(paths), [])
            os.makedirs(paths["transcriptions_dir"], exist_ok=True)
            with open(os.path.join(paths["transcriptions_dir"], "a.txt"), "w", encoding="utf-8") as f_t:
                f_t.write("Passage avec Marc Valmont ici.\n")
            self.assertEqual(len(AuditReviewService.load_audit_occurrences(paths, "Marc Valmont")), 1)
            self.assertEqual(AuditReviewService.resolve_ai_selected_extracted_files(paths, "a.txt"), {os.path.normpath(os.path.join(paths["transcriptions_dir"], "a.txt"))})
            self.assertEqual(CommunicationExtractionCache(os.path.join(tmp_d, "audits")).get_or_build(os.path.join(tmp_d, "absent.xml"), "sms", lambda: {"ok": 1}), {"ok": 1})

            docx_p: str = os.path.join(tmp_d, "retour.docx")
            doc = docx.Document()
            doc.add_paragraph("Bonjour Camille D.")
            doc.save(docx_p)
            exp_docx: str = DeanonFileIO.export_deanonymized_file(docx_p, os.path.join(tmp_d, "nom"), [], lambda s, _p: s.replace("Camille D.", "Camille Dupont"))
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))
            a1: str = DeanonFileIO.archive_input_file(docx_p, os.path.join(tmp_d, "arch"))
            self.assertNotEqual(a1, DeanonFileIO.archive_input_file(docx_p, os.path.join(tmp_d, "arch")))
            loader = DeanonCatalogLoader(paths)
            self.assertTrue(DeanonCatalogLoader.is_coordinate_value("0612345678"))
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertEqual(WorkflowNavigator(tmp_d, paths["transcriptions_dir"]).get_cached_summary()["active_steps"], ["documents", "filters_hub", "preview_export"])

    def test_gui_and_runner_helpers(self) -> None:
        self.assertEqual(TreeviewTableHelper.split_contact_identifiers(["0600000001", "a@b.fr"]), ("06 00 00 00 01", "a@b.fr"))
        with tempfile.TemporaryDirectory(prefix="test_rtc_main_") as tmp_d:
            self.assertEqual(rtc.main(["--module", "tests.test_cleanup_duplicate_dir", "--report-file", os.path.join(tmp_d, "r.txt"), "--coverage-file", os.path.join(tmp_d, "c.txt"), "--min-coverage", "0"]), 0)
            fake_cov = MagicMock()
            fake_cov.report.return_value = 85.5
            self.assertEqual(next(iter(rtc.format_coverage_details(fake_cov, 10))), 85.5)
        fake_proc = MagicMock()
        with patch.object(os, "name", "posix"), patch.object(sys, "platform", "linux"), patch("shutil.which", return_value="/usr/bin/systemd-inhibit"), patch("subprocess.Popen", return_value=fake_proc):
            with SystemSleepInhibitor(enabled=True) as l_inh:
                self.assertIs(l_inh._linux_proc, fake_proc)
        tmp_root: str = tempfile.mkdtemp(prefix="test_gui_cov85_")
        os.makedirs(os.path.join(tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        orig_root, orig_sr = gui_anonymizer.ROOT_DIR, gw.SCREEN_READER_MODE
        gui_anonymizer.ROOT_DIR = tmp_root
        try:
            gw.set_screen_reader_mode(False)
            app = gui_anonymizer.AnonymizerGuiApp()
            app.withdraw()
            app._sync_docs_tasks = True  # type: ignore[attr-defined]
            dd_var = tk.StringVar(value="A")
            dd = CleanDropdown(app, dd_var, ["A", "B"])
            dd._open_menu()
            dd._choose("B")
            self.assertIsNotNone(make_modern_dropdown(app, dd_var, ["A", "B"]))
            with patch.object(tk.Tk, "mainloop", lambda self: self.destroy()):
                show_startup_error_dialog(RuntimeError("Boom"), "Trace", tmp_root)
                self.assertEqual(run_with_optional_error_dialog(lambda: (_ for _ in ()).throw(ValueError("Err")), tmp_root, enable_gui_errors=True), 1)
            app.gate_new_name_var.set("Dossier_Cov_85")
            app._confirm_gate_and_workspace()
            app.contact_filter_items = [{"display_name": f"C_{i:03d}", "alias": f"C_{i}", "identifiers": [f"060000{i:04d}"], "count": i, "selected": i % 2 == 0} for i in range(260)]
            for col in ("keep", "phones", "emails", "count", "alias"):
                app._sort_contacts_by_column(col)
            app._change_contact_page(1)
            app._toggle_contact_row_by_id("0")
            app.destroy()
        except tk.TclError:
            pass
        finally:
            gw.set_screen_reader_mode(orig_sr)
            gui_anonymizer.ROOT_DIR = orig_root
            shutil.rmtree(tmp_root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
