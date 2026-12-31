# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests des cas limites critiques : relance Étape 7, async, collisions et isolation."""

import json
import os
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.gui_async_tasks import GuiAsyncTaskOrchestrator
from doc_anonymizer.gui_chat_loader_mixin import GuiChatLoaderMixin
from doc_anonymizer.gui_table_utils import make_throttled_ui_progress
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import HeadlessMixinsHost, _make_var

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

    def test_deanon_nested_aliases_no_cascade_collision(self) -> None:
        """Vérifie l'absence de collision en cascade sur des alias imbriqués."""
        text = "Entretien avec Contact_1 et Contact_10 puis Camille D. et Camille."
        proposals = [
            {"token": "Contact_1", "proposed": "Contact_10", "apply": True},
            {"token": "Contact_10", "proposed": "Marc Lefevre", "apply": True},
            {"token": "Camille", "proposed": "Camille Dupont", "apply": True},
            {"token": "Camille D.", "proposed": "Camille Durand", "apply": True},
        ]
        restored = DocumentDeanonymizer.apply_replacements_to_text(text, proposals)
        self.assertEqual(
            restored,
            "Entretien avec Contact_10 et Marc Lefevre puis Camille Durand et Camille Dupont.",
        )

    def test_ignored_contact_propagation_to_whitelist_and_masking(self) -> None:
        """Vérifie qu'un contact ignoré à l'Étape 2 est exclu des listes autorisées Étape 6."""
        with tempfile.TemporaryDirectory(prefix="test_ignore_prop_") as tmpdir:
            ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Ignore_Prop")
            paths = WorkspaceManager.resolve_workspace_paths(ini_p)
            src_csv = os.path.join(paths["input_contacts_dir"], "carnet.csv")
            with open(src_csv, "w", encoding="utf-8-sig", newline="") as f_c:
                f_c.write(
                    "First Name,Last Name,E-mail 1 - Value\n"
                    "Alice,Gardee,alice@ex.fr\n"
                    "Bob,Ignore,bob@ex.fr\n"
                )
            importer = ContactCatalogImporter(paths, ini_p)
            items = importer.load_filter_items()
            for it in items:
                if it["display_name"] == "Bob Ignore":
                    it["decision"] = "ignore"
                    it["selected"] = False
            importer.save_filter_selection(items)
            with open(
                os.path.join(paths["contacts_dir"], "whitelist_contacts.json"),
                "r",
                encoding="utf-8",
            ) as f_wl:
                wl_entries = json.load(f_wl)
            self.assertIn("alice@ex.fr", wl_entries)
            self.assertNotIn("bob@ex.fr", wl_entries)

            from doc_anonymizer.contact_selection_store import ContactSelectionStore
            from doc_anonymizer.extraction_runner import DocumentExtractionRunner

            _, allowed_emails, _ = ContactSelectionStore.resolve_allowed_sets(
                paths["contacts_dir"], lambda p: p
            )
            self.assertIsNotNone(allowed_emails)
            self.assertIn("alice@ex.fr", allowed_emails or set())
            self.assertNotIn("bob@ex.fr", allowed_emails or set())

            cfg = PipelineConfig(ini_p)
            _, runner_emails = DocumentExtractionRunner(cfg).load_all_filter_contacts()
            self.assertIn("alice@ex.fr", runner_emails or set())
            self.assertNotIn("bob@ex.fr", runner_emails or set())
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
        for fn_flush in list(scheduled):
            if callable(fn_flush):
                fn_flush()
        self.assertEqual(delivered, [("Analyse 1/5", 1, 5), ("Analyse 5/5", 5, 5)])

    def test_async_workspace_switch_a_to_b_drops_stale_sms_and_chats(self) -> None:
        """Vérifie qu'une bascule A -> B rejette les résultats obsolètes sur SMS et Chats."""
        started = threading.Event()
        release_a = threading.Event()
        applied: list[str] = []
        pending_ui: list[object] = []

        host = HeadlessMixinsHost("dossier_A/config.ini")
        host.chat_files_summary_var = _make_var("")  # type: ignore[attr-defined]
        host._render_chat_filter_tree = lambda reset_scroll=False: None  # type: ignore[attr-defined]
        host._force_async_bg = True  # type: ignore[attr-defined]
        host.after = lambda _delay, fn: pending_ui.append(fn)  # type: ignore[attr-defined]

        def _slow_scan_a() -> str:
            started.set()
            release_a.wait(timeout=2.0)
            return "RESULTAT_DOSSIER_A"

        GuiAsyncTaskOrchestrator.run_workspace_task(
            host,
            task_key="sms_load",
            ini_path="dossier_A/config.ini",
            loading_msg="Scan SMS A...",
            worker_fn=_slow_scan_a,
            apply_fn=applied.append,
        )
        self.assertTrue(started.wait(timeout=1.5))
        host.current_ini_var.set("dossier_B/config.ini")
        release_a.set()
        for _ in range(50):
            if pending_ui:
                break
            time.sleep(0.01)
        for cb in list(pending_ui):
            if callable(cb):
                cb()
        self.assertEqual(applied, [])

        GuiChatLoaderMixin._apply_loaded_chat_data(
            host,  # type: ignore[arg-type]
            "dossier_A/config.ini",
            ["whatsapp_A.json"],
            [{"conversation": "Conv_A", "selected": True}],
        )
        self.assertEqual(host.chat_filter_items, [])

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
            self.assertEqual(ext.extract_file(bad_pdf).documents, [])
            with patch("builtins.open", side_effect=PermissionError("Fichier verrouillé")):
                with self.assertRaises(PermissionError):
                    ext.extract_file(locked_txt)

if __name__ == "__main__":
    unittest.main()
