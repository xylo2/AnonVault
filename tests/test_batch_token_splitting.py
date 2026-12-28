# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests du découpage des lots IA par budget de tokens et de l'UI Étapes 6/8."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.batch_splitter import (
    estimate_tokens,
    split_document_into_blocks,
    summarize_batch_folders,
)
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestBatchTokenSplitting(unittest.TestCase):
    """Vérifie le découpage par budget de tokens et les contrôles Étapes 6 et 8."""

    def test_split_document_preserves_message_boundaries_and_repeats_header(
        self,
    ) -> None:
        """Un document dépassant le budget est scindé entre e-mails sans coupure."""
        emails = []
        for idx in range(1, 35):
            emails.append(
                f"De : Utilisateur_A\nDate : 0{idx % 9 + 1}/03/2026 10:00\n"
                f"Objet : Message numéro {idx}\n"
                + ("Contenu détaillé de l'échange juridique. " * 35)
                + "\n"
            )
        full_text = "\n".join(emails)
        blocks = split_document_into_blocks(
            full_text, "extracted_texts/2026-03/Emails/fil.txt", max_tokens=4000
        )
        self.assertGreaterEqual(len(blocks), 3)
        for pos, blk in enumerate(blocks, start=1):
            self.assertIn(f"(partie {pos}/{len(blocks)})", blk)
            self.assertLessEqual(estimate_tokens(blk), 4200)
        reconstructed = "".join(
            blk.split("#" * 72 + "\n", 2)[-1] for blk in blocks
        )
        self.assertIn("Message numéro 1\n", reconstructed)
        self.assertIn("Message numéro 34\n", reconstructed)
    def test_runner_groups_batches_by_folder_token_budget(self) -> None:
        """Plusieurs fichiers basculent dans batch_02 dès que le budget est atteint."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_path = os.path.join(tmpdir, "config.ini")
            with open(ini_path, "w", encoding="utf-8") as f_ini:
                f_ini.write("[anonymization]\nmax_batch_tokens = 4000\n")
            cfg = PipelineConfig(ini_path)
            os.makedirs(cfg.transcriptions_dir, exist_ok=True)
            for idx in range(1, 5):
                fpath = os.path.join(cfg.transcriptions_dir, f"doc_{idx}.txt")
                with open(fpath, "w", encoding="utf-8") as f_doc:
                    f_doc.write(f"Document {idx}\n\n" + ("Texte neutre. " * 900))
            runner = DocumentAnonymizationRunner(cfg)
            runner.run()
            batches = summarize_batch_folders(cfg.results_dir)
            self.assertGreaterEqual(len(batches), 2)
            self.assertEqual(batches[0]["name"], "batch_01")
            self.assertEqual(batches[1]["name"], "batch_02")

    def test_incremental_run_fills_incomplete_batch_without_reprocessing(self) -> None:
        """Une reprise incrémentale complète batch_01 avant d'ouvrir batch_02."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_path = os.path.join(tmpdir, "config.ini")
            with open(ini_path, "w", encoding="utf-8") as f_ini:
                f_ini.write("[anonymization]\nmax_batch_tokens = 5000\n")
            cfg = PipelineConfig(ini_path)
            os.makedirs(cfg.transcriptions_dir, exist_ok=True)
            doc1 = os.path.join(cfg.transcriptions_dir, "doc_1.txt")
            with open(doc1, "w", encoding="utf-8") as f_d1:
                f_d1.write("Doc 1\n\n" + ("Ligne courte. " * 350))
            DocumentAnonymizationRunner(cfg).run()
            b1_after_first = summarize_batch_folders(cfg.results_dir)
            self.assertEqual(len(b1_after_first), 1)
            self.assertEqual(b1_after_first[0]["file_count"], 1)

            doc2 = os.path.join(cfg.transcriptions_dir, "doc_2.txt")
            with open(doc2, "w", encoding="utf-8") as f_d2:
                f_d2.write("Doc 2\n\n" + ("Ligne courte. " * 350))
            doc3 = os.path.join(cfg.transcriptions_dir, "doc_3.txt")
            with open(doc3, "w", encoding="utf-8") as f_d3:
                f_d3.write("Doc 3\n\n" + ("Ligne longue. " * 1100))
            runner2 = DocumentAnonymizationRunner(cfg)
            runner2.run()
            self.assertEqual(runner2.processed_in_session, 2)
            batches = summarize_batch_folders(cfg.results_dir)
            self.assertEqual(len(batches), 2)
            self.assertEqual(batches[0]["file_count"], 2)
    def test_split_document_preserves_tokens_and_deanonymizes_roundtrip(
        self,
    ) -> None:
        """Les jetons numérotés restent cohérents et réversibles entre parties."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_path = os.path.join(tmpdir, "config.ini")
            with open(ini_path, "w", encoding="utf-8") as f_ini:
                f_ini.write(
                    "[anonymization]\n"
                    "max_batch_tokens = 4000\n"
                    "numbered_placeholders = true\n"
                    "[anonymizer]\n"
                    "extra_locations = Versailles\n"
                )
            cfg = PipelineConfig(ini_path)
            os.makedirs(os.path.dirname(cfg.manual_contacts_file), exist_ok=True)
            with open(cfg.manual_contacts_file, "w", encoding="utf-8") as f_man:
                f_man.write("Camille Valmont = Camille V.\n")
            os.makedirs(cfg.transcriptions_dir, exist_ok=True)
            long_src = os.path.join(cfg.transcriptions_dir, "entretien.txt")
            paragraphs = [
                f"Échange {i} avec Camille Valmont à Versailles.\n"
                + ("Détail factuel du dossier juridique. " * 35)
                for i in range(1, 25)
            ]
            with open(long_src, "w", encoding="utf-8") as f_src:
                f_src.write("\n\n".join(paragraphs))

            DocumentAnonymizationRunner(cfg).run()
            batches = summarize_batch_folders(cfg.results_dir)
            self.assertGreaterEqual(len(batches), 2)

            deanon = DocumentDeanonymizer(
                {
                    "results_dir": cfg.results_dir,
                    "audit_report_file": cfg.audit_report_file,
                    "contacts_file": cfg.contacts_file,
                    "manual_contacts_file": cfg.manual_contacts_file,
                    "discovered_contacts_file": cfg.discovered_contacts_file,
                    "discovered_chats_file": cfg.discovered_chats_file,
                }
            )
            merged_anon = []
            for b_info in batches:
                for fname in sorted(os.listdir(b_info["path"])):
                    with open(
                        os.path.join(b_info["path"], fname),
                        "r",
                        encoding="utf-8",
                    ) as f_part:
                        merged_anon.append(f_part.read())
            combined = "\n".join(merged_anon)
            self.assertNotIn("Camille Valmont", combined)
            self.assertIn("[LIEU_01]", combined)
            proposals = deanon.analyze_text(combined)
            restored = deanon.apply_replacements_to_text(combined, proposals)
            self.assertIn("Camille Valmont", restored)
            self.assertIn("Versailles", restored)

    def test_gui_step6_preset_step8_batch_selector_and_reset_sync(self) -> None:
        """L'Étape 6 règle le gabarit, l'Étape 8 pré-remplit et se vide au reset."""
        with tempfile.TemporaryDirectory() as tmpdir:
            app = acquire_shared_gui_app(tmpdir)
            try:
                ini_path = app.controller.create_workspace("Test_Lots_IA")
                app.current_ini_var.set(ini_path)
                app._set_workflow_mode("ia", navigate=True)
                app._show_page("run")
                light_label = [
                    k for k in app.BATCH_PRESET_TOKENS if "25 000" in k
                ][0]
                app.batch_preset_var.set(light_label)
                app._on_batch_preset_selected(light_label)
                saved = WorkspaceSettingsManager.load_settings(ini_path)
                self.assertEqual(saved["max_batch_tokens"], 25000)

                res_dir = app.controller.resolve_workspace_paths(ini_path)[
                    "results_dir"
                ]
                b1 = os.path.join(res_dir, "batch_01")
                os.makedirs(b1, exist_ok=True)
                with open(
                    os.path.join(b1, "anonymized_part_001.txt"),
                    "w",
                    encoding="utf-8",
                ) as f_out:
                    f_out.write("Contenu anonymisé de test " * 40)

                app._show_page("export")
                self.assertIn("batch_01", app.export_batch_choice_var.get())
                with patch("tkinter.messagebox.showinfo"):
                    app._copy_prompt_with_selected_batch()
                copied = app.clipboard_get()
                self.assertIn("TRANSMISSION DU LOT batch_01 (1/1)", copied)

                with patch("tkinter.messagebox.askyesno", return_value=True):
                    app._confirm_and_reset_processing()
                app._show_page("export")
                self.assertEqual(
                    app.export_batch_choice_var.get(),
                    "Aucun lot généré pour l'instant",
                )
            finally:
                release_shared_gui_app(app)
