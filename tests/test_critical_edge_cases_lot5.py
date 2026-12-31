# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests des cas limites critiques : relance Étape 7, async, throttle et résilience."""

import os
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.gui_async_tasks import GuiAsyncTaskOrchestrator
from doc_anonymizer.gui_table_utils import make_throttled_ui_progress
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import (
    HeadlessMixinsHost,
    acquire_shared_gui_app,
    release_shared_gui_app,
)


class TestCriticalEdgeCasesLot5(unittest.TestCase):
    """Couvre les scénarios critiques de cohérence des données et d'asynchronisme."""

    def test_step7_mask_to_ignore_and_run_anonymize_only(self) -> None:
        """Vérifie la relance rapide après bascule Masqué -> Ignoré à l'Étape 7."""
        with tempfile.TemporaryDirectory(prefix="test_step7_reanon_") as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Step7_Toggle")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            src_doc = os.path.join(paths["sources_dir"], "2026-04-01_note.txt")
            with open(src_doc, "w", encoding="utf-8") as f_s:
                f_s.write("Réunion avec Horizon Bleue le 01/04/2026.\n")

            AuditReviewService.approve_audit_mask(paths, "Horizon Bleue", "Horizon B.")
            cfg = PipelineConfig(ini_p)
            cfg.enable_ocr = False
            cfg.enable_audio = False
            cfg.extraction_workers = 1
            DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()

            batch_files = [
                os.path.join(dp, fn)
                for dp, _, files in os.walk(paths["results_dir"])
                for fn in files
                if fn.endswith(".txt")
            ]
            self.assertTrue(batch_files)
            with open(batch_files[0], "r", encoding="utf-8") as f_b1:
                self.assertIn("Horizon B.", f_b1.read())

            AuditReviewService.reset_audit_decision(paths, "Horizon Bleue")
            AuditReviewService.exclude_audit_false_positive(paths, "Horizon Bleue")
            DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_anonymize_only(
                reset_results=True
            )

            batch_files_2 = [
                os.path.join(dp, fn)
                for dp, _, files in os.walk(paths["results_dir"])
                for fn in files
                if fn.endswith(".txt")
            ]
            with open(batch_files_2[0], "r", encoding="utf-8") as f_b2:
                updated_txt = f_b2.read()
                self.assertIn("Horizon Bleue", updated_txt)
                self.assertNotIn("Horizon B.", updated_txt)
    def test_throttled_ui_progress_coalesces_bursts(self) -> None:
        """Vérifie la régulation des rafales de notifications UI."""
        scheduled: list[object] = []
        delivered: list[tuple[str, int, int]] = []
        host = HeadlessMixinsHost()
        host.after = lambda _delay, fn: scheduled.append(fn)  # type: ignore[attr-defined]

        callback = make_throttled_ui_progress(
            host,
            lambda msg, cur, tot: delivered.append((msg, cur, tot)),
            min_interval_s=60.0,
        )
        for idx in range(1, 5):
            callback(f"Analyse {idx}/5", idx, 5)
        self.assertEqual(len(scheduled), 1)
        callback("Analyse 5/5", 5, 5)
        self.assertEqual(len(scheduled), 2)
        for fn_flush in list(scheduled):
            if callable(fn_flush):
                fn_flush()
        self.assertEqual(
            delivered, [("Analyse 1/5", 1, 5), ("Analyse 5/5", 5, 5)]
        )

    def test_async_workspace_switch_a_to_b_drops_stale_result(self) -> None:
        """Vérifie qu'une bascule A -> B en cours de scan asynchrone ignore A."""
        started = threading.Event()
        release_a = threading.Event()
        applied: list[str] = []
        pending_ui: list[object] = []

        host = HeadlessMixinsHost("dossier_A/config.ini")
        host._force_async_bg = True  # type: ignore[attr-defined]
        host.after = lambda _delay, fn: pending_ui.append(fn)  # type: ignore[attr-defined]

        def _slow_scan_a() -> str:
            started.set()
            release_a.wait(timeout=2.0)
            return "RESULTAT_DOSSIER_A"

        launched = GuiAsyncTaskOrchestrator.run_workspace_task(
            host,
            task_key="contacts_scan",
            ini_path="dossier_A/config.ini",
            loading_msg="Scan A...",
            worker_fn=_slow_scan_a,
            apply_fn=applied.append,
        )
        self.assertTrue(launched)
        self.assertTrue(started.wait(timeout=1.5))

        host.current_ini_var.set("dossier_B/config.ini")
        release_a.set()
        for _ in range(50):
            if pending_ui:
                break
            time.sleep(0.01)
        self.assertTrue(pending_ui)
        for cb in list(pending_ui):
            if callable(cb):
                cb()
        self.assertEqual(applied, [])

    def test_full_gui_async_flow_under_xvfb(self) -> None:
        """Exerce le chargement asynchrone réel des écrans GUI sous Xvfb."""
        with tempfile.TemporaryDirectory(prefix="test_gui_async_xvfb_") as tmpdir:
            try:
                app = acquire_shared_gui_app(tmpdir, sync_tasks=False)
            except tk.TclError:
                self.skipTest("Affichage Tkinter indisponible")
                return
            try:
                ini_p = app.controller.create_workspace("Dossier_Async_Xvfb")
                app.current_ini_var.set(ini_p)
                app._show_page("setup")
                app.update()
                app._force_async_bg = True  # type: ignore[attr-defined]
                app._contacts_loaded_ini = ""  # type: ignore[attr-defined]
                app._refresh_contact_filter_list()
                deadline = time.monotonic() + 3.0
                while time.monotonic() < deadline:
                    app.update()
                    if getattr(app, "_contacts_loaded_ini", "") == ini_p:
                        break
                    time.sleep(0.02)
                self.assertEqual(getattr(app, "_contacts_loaded_ini", ""), ini_p)
            finally:
                app._force_async_bg = False  # type: ignore[attr-defined]
                release_shared_gui_app(app)

    def test_resilience_on_corrupted_and_locked_archives(self) -> None:
        """Vérifie la tolérance aux archives .pst/.xml/.pdf corrompues ou verrouillées."""
        with tempfile.TemporaryDirectory(prefix="test_corrupt_arch_") as tmpdir:
            bad_pst = os.path.join(tmpdir, "corrompu.pst")
            bad_xml = os.path.join(tmpdir, "sms_tronque.xml")
            bad_pdf = os.path.join(tmpdir, "document_casse.pdf")
            locked_txt = os.path.join(tmpdir, "verrouille.txt")
            with open(bad_pst, "wb") as f_pst:
                f_pst.write(b"NOT_A_VALID_PST_HEADER\x00\xff")
            with open(bad_xml, "w", encoding="utf-8") as f_xml:
                f_xml.write("<smses><sms address='0600000001'")
            with open(bad_pdf, "wb") as f_pdf:
                f_pdf.write(b"%PDF-1.7\n%%CORRUPTED_STREAM\n")
            with open(locked_txt, "w", encoding="utf-8") as f_lk:
                f_lk.write("Secret\n")

            ext = DocumentExtractor()
            res_pst = ext.inspect_email_archive(bad_pst)
            self.assertTrue(res_pst is None or res_pst.get("total_messages") == 0)
            with self.assertRaises(ET.ParseError):
                ext.inspect_sms_xml(bad_xml)
            pdf_res = ext.extract_file(bad_pdf)
            self.assertEqual(pdf_res.documents, [])

            with patch("builtins.open", side_effect=PermissionError("Fichier verrouillé")):
                with self.assertRaises(PermissionError):
                    ext.extract_file(locked_txt)


if __name__ == "__main__":
    unittest.main()
