# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires ciblés sur scanner phonétique, restitution, caches et cycle GUI."""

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
class TestResidualScannerAndDeanonIO(unittest.TestCase):
    """Vérifie le rapprochement phonétique des noms et la restitution DOCX."""

    def test_fuzzy_surname_suggestion_and_candidate_validation(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_phon_scan_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n"
                )
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nmarc\nsophie\n")
            with open(os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8") as f_c:
                f_c.write("Camille Valmont = Camille V.\nMarc Delacroix = Marc D.\n")

            cfg = PipelineConfig(ini_p)
            rules = ContactRulesLoader(cfg)
            rules.load_all()
            scanner = ResidualNameScanner(cfg, rules)
            self.assertEqual(
                scanner.suggest_alias_from_fuzzy_last_name("Camille Valmon"),
                ("Camille V.", "Valmont"),
            )
            self.assertIsNone(scanner.suggest_alias_from_fuzzy_last_name("Camille"))
            self.assertEqual(
                scanner.extract_candidates_from_text("Consultation avec Dr Delacroix."),
                ["Delacroix"],
            )
            self.assertTrue(scanner.is_entry_still_valid("Delacroix"))
            self.assertFalse(scanner.is_entry_still_valid("Camille"))

    def test_docx_deanonymization_and_atomic_write_retry(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_deanon_atom_") as tmp_d:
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
            exp_docx: str = DeanonFileIO.export_deanonymized_file(
                docx_p,
                os.path.join(tmp_d, "nom"),
                [],
                lambda s, _p: s.replace("Camille D.", "Camille Dupont"),
            )
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))

    def test_step1_zip_detection_comm_cache_and_navigator_defaults(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_step1_nav_") as tmp_d:
            paths = {
                "workspace_root": tmp_d,
                "sources_dir": tmp_d,
                "results_dir": os.path.join(tmp_d, "res"),
                "transcriptions_dir": os.path.join(tmp_d, "tr"),
                "audit_copy_file": "",
                "audit_report_file": "",
                "manual_contacts_file": "",
                "excluded_words_file": "",
                "mapping_file": "",
            }
            zip_p: str = os.path.join(tmp_d, "archive.zip")
            with zipfile.ZipFile(zip_p, "w") as zf:
                zf.writestr("a.txt", "test")
            self.assertEqual(WorkspaceStep1Scanner.detect_zip_files(paths), [zip_p])
            self.assertEqual(AuditReviewService.load_dashboard_stats(paths), {})
            cache = CommunicationExtractionCache(os.path.join(tmp_d, "audits"))
            self.assertEqual(
                cache.get_or_build(os.path.join(tmp_d, "x.xml"), "sms", lambda: {"ok": 1}),
                {"ok": 1},
            )
            loader = DeanonCatalogLoader(paths)
            loader.register_doc_candidate("anon.txt", "real.txt", "Test")
            self.assertIn("anon.txt", loader.doc_ref_to_candidates)
            nav = WorkflowNavigator(tmp_d, paths["transcriptions_dir"])
            self.assertEqual(
                nav.get_cached_summary()["active_steps"],
                ["documents", "filters_hub", "preview_export"],
            )
class TestGuiLifecycleDropdownAndCodeRules(unittest.TestCase):
    """Vérifie CleanDropdown, les modales d'erreur, le cycle de vie et check_code_rules."""

    def test_code_rules_cli_and_runner_coverage_formatter(self) -> None:
        ccr_path: str = os.path.join(ROOT_DIR, "tools", "check_code_rules.py")
        with patch.object(sys, "argv", [ccr_path]), self.assertRaises(SystemExit) as cm:
            runpy.run_path(ccr_path, run_name="__main__")
        self.assertEqual(cm.exception.code, 0)

        with tempfile.TemporaryDirectory(prefix="test_rtc_main_") as tmp_d:
            rc: int = rtc.main([
                "--module", "tests.test_cleanup_duplicate_dir",
                "--report-file", os.path.join(tmp_d, "r.txt"),
                "--coverage-file", os.path.join(tmp_d, "c.txt"),
                "--min-coverage", "0",
            ])
            self.assertEqual(rc, 0)
            fake_cov = MagicMock()
            fake_cov.report.return_value = 85.5
            self.assertEqual(next(iter(rtc.format_coverage_details(fake_cov, 10))), 85.5)

    def test_clean_dropdown_and_startup_error_dialog(self) -> None:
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
            self.assertEqual(
                run_with_optional_error_dialog(
                    lambda: (_ for _ in ()).throw(ValueError("Err")),
                    ".",
                    enable_gui_errors=True,
                ),
                1,
            )

    def test_window_lifecycle_shortcuts_flush_and_dialogs(self) -> None:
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
            with patch("doc_anonymizer.gui_window_lifecycle.ExportGuideDialog") as m_gd, patch(
                "doc_anonymizer.gui_window_lifecycle.WorkspaceSettingsDialog"
            ) as m_sd:
                dummy._show_calendar_export_popup()
                dummy._open_help_dialog(1)
                dummy._show_export_guide_popup()
                dummy._open_workspace_settings_dialog()
                self.assertEqual((m_gd.call_count, m_sd.call_count), (3, 1))
            dummy._on_close_requested()
            self.assertEqual((shown, flushed), (["sms"], ["search", "c"]))
        finally:
            os.remove(ini_path)
