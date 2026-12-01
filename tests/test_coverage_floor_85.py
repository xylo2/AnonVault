# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier rapides sur le rapprochement phonétique, les cycles GUI et les outils."""

import os
import runpy
import sys
import tempfile
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
import zipfile
import docx

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.core_utils import SharedCoreUtils
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.comm_cache_index import CommunicationExtractionCache
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_dropdown import CleanDropdown, make_modern_dropdown
from doc_anonymizer.gui_startup_error import (
    run_with_optional_error_dialog,
    show_startup_error_dialog,
)
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin
from doc_anonymizer.residual_name_scanner import ResidualNameScanner
from doc_anonymizer.workflow_navigator import WorkflowNavigator
from doc_anonymizer.workspace_step1_scanner import WorkspaceStep1Scanner
import tools.run_tests_clip as rtc


class _DummyLifecycleApp(GuiWindowLifecycleMixin):
    """Doublure légère héritant de GuiWindowLifecycleMixin pour les tests unitaires."""


class TestCoverageFloor85(unittest.TestCase):
    """Valide le rapprochement phonétique, la restitution et les cycles GUI."""

    def test_residual_scanner_phonetic_suggestions_and_deanon_io(self) -> None:
        """Vérifie que ResidualNameScanner propose des alias sur variantes proches."""
        ccr_path: str = os.path.join(ROOT_DIR, "tools", "check_code_rules.py")
        with patch.object(sys, "argv", [ccr_path]), self.assertRaises(SystemExit) as cm:
            runpy.run_path(ccr_path, run_name="__main__")
        self.assertEqual(cm.exception.code, 0)
        with tempfile.TemporaryDirectory(prefix="test_phon_scan_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n")
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\nsophie\n")
            with open(os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8") as f_c:
                f_c.write("Camille Valmont = Camille V.\nMarc Delacroix = Marc D.\n")

            cfg = PipelineConfig(ini_p)
            rules = ContactRulesLoader(cfg)
            rules.load_all()
            scanner = ResidualNameScanner(cfg, rules)
            self.assertEqual(scanner.suggest_alias_from_fuzzy_last_name("Camille Valmon"), ("Camille V.", "Valmont"))
            self.assertIsNone(scanner.suggest_alias_from_fuzzy_last_name("Camille"))
            self.assertEqual(scanner.extract_candidates_from_text("Consultation avec Dr Delacroix."), ["Delacroix"])
            self.assertTrue(scanner.is_entry_still_valid("Delacroix"))
            self.assertFalse(scanner.is_entry_still_valid("Camille"))

            target_f: str = os.path.join(tmp_d, "atom.txt")
            SharedCoreUtils.atomic_write_text(target_f, "v1")
            with patch("time.sleep"), patch("os.replace", side_effect=PermissionError("verrou")):
                SharedCoreUtils.atomic_write_text(target_f, "v2")
            with open(target_f, encoding="utf-8") as f_at:
                self.assertEqual(f_at.read(), "v2")

            docx_p: str = os.path.join(tmp_d, "retour.docx")
            doc = docx.Document()
            doc.add_paragraph("Bonjour Camille D.")
            doc.save(docx_p)
            exp_docx: str = DeanonFileIO.export_deanonymized_file(docx_p, os.path.join(tmp_d, "nom"), [], lambda s, _p: s.replace("Camille D.", "Camille Dupont"))
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))
            paths = {"workspace_root": tmp_d, "sources_dir": tmp_d, "results_dir": os.path.join(tmp_d, "res"), "transcriptions_dir": os.path.join(tmp_d, "tr"), "audit_copy_file": "", "audit_report_file": "", "manual_contacts_file": "", "excluded_words_file": "", "mapping_file": ""}
            zip_p: str = os.path.join(tmp_d, "archive.zip")
            with zipfile.ZipFile(zip_p, "w") as zf:
                zf.writestr("a.txt", "test")
            self.assertEqual(WorkspaceStep1Scanner.detect_zip_files(paths), [zip_p])
            self.assertEqual(AuditReviewService.load_dashboard_stats(paths), {})
            self.assertEqual(CommunicationExtractionCache(os.path.join(tmp_d, "audits")).get_or_build(os.path.join(tmp_d, "x.xml"), "sms", lambda: {"ok": 1}), {"ok": 1})
            loader = DeanonCatalogLoader(paths)
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertEqual(WorkflowNavigator(tmp_d, paths["transcriptions_dir"]).get_cached_summary()["active_steps"], ["documents", "filters_hub", "preview_export"])

    def test_window_lifecycle_dialogs_dropdown_and_runner(self) -> None:
        """Valide GuiWindowLifecycleMixin, CleanDropdown et le runner sans fenêtre complète."""
        with tempfile.TemporaryDirectory(prefix="test_rtc_main_") as tmp_d:
            self.assertEqual(rtc.main(["--module", "tests.test_cleanup_duplicate_dir", "--report-file", os.path.join(tmp_d, "r.txt"), "--coverage-file", os.path.join(tmp_d, "c.txt"), "--min-coverage", "0"]), 0)
            fake_cov = MagicMock()
            fake_cov.report.return_value = 85.5
            self.assertEqual(next(iter(rtc.format_coverage_details(fake_cov, 10))), 85.5)

        root = tk.Tk()
        try:
            dd_var = tk.StringVar(value="A")
            dd = CleanDropdown(root, dd_var, ["A", "B"])
            dd._open_menu()
            dd._choose("B")
            self.assertEqual(dd_var.get(), "B")
            self.assertIsNotNone(make_modern_dropdown(root, dd_var, ["A", "B"]))
        finally:
            root.destroy()

        with patch.object(tk.Tk, "mainloop", lambda self: self.destroy()):
            show_startup_error_dialog(RuntimeError("Boom"), "Trace", ".")
            self.assertEqual(run_with_optional_error_dialog(lambda: (_ for _ in ()).throw(ValueError("Err")), ".", enable_gui_errors=True), 1)

        with tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False, encoding="utf-8") as f_ini:
            f_ini.write("[anonymization]\n")
            ini_path: str = f_ini.name
        try:
            flushed, shown = [], []
            st_state = {"v": ""}
            dummy = _DummyLifecycleApp()
            dummy.__dict__.update(
                _closing=False, _maximized_once=False, is_running=False, current_proc=None,
                active_page_key="setup", _ui_prefs_file="", _last_focus_refresh_ts=0.0,
                current_ini_var=SimpleNamespace(get=lambda: ini_path),
                status_var=SimpleNamespace(get=lambda: st_state["v"], set=lambda v: st_state.update(v=v)),
                nav_buttons={"documents": 1, "setup": 2, "sms": 3},
                ent_contact_search=MagicMock(), _contact_save_after_id="t1",
                _persist_contact_filter_now=lambda: flushed.append("c"),
                _persist_sms_filter_now=lambda: None, _persist_chat_filter_now=lambda: None,
                after_cancel=lambda _id: None, tk=SimpleNamespace(call=lambda *_a: ()),
                quit=lambda: None, destroy=lambda: None, _show_page=shown.append,
                _on_contact_search_typed=lambda: flushed.append("search"),
                _on_sms_search_typed=lambda: None, _on_chat_search_typed=lambda: None,
                _refresh_workspace_counters=lambda: None, _refresh_contact_filter_list=lambda: None,
                wm_state=lambda _s: (_ for _ in ()).throw(tk.TclError("no zoom")),
                wm_attributes=lambda *_a: (_ for _ in ()).throw(tk.TclError("no attr")),
                winfo_screenwidth=lambda: 1280, winfo_screenheight=lambda: 800, geometry=lambda _g: None,
                controller=SimpleNamespace(resolve_workspace_paths=lambda _p: {"results_dir": ""}),
            )
            dummy._maximize_main_window()
            dummy._focus_contact_search()
            dummy._clear_active_search()
            dummy._step_page(1)
            with patch("doc_anonymizer.gui_window_lifecycle.ExportGuideDialog") as m_gd, patch("doc_anonymizer.gui_window_lifecycle.WorkspaceSettingsDialog") as m_sd:
                dummy._show_calendar_export_popup()
                dummy._open_help_dialog(1)
                dummy._show_export_guide_popup()
                dummy._open_workspace_settings_dialog()
                self.assertEqual((m_gd.call_count, m_sd.call_count), (3, 1))
            dummy._on_close_requested()
            self.assertEqual((shown, flushed), (["sms"], ["search", "c"]))
        finally:
            os.remove(ini_path)
