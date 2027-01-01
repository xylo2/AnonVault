# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires du Lot 5B : double plafond de lots, bilan Étape 6 et Étape 7."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.batch_writer import AnonymizedBatchWriter
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.gui_audit_export_mixin import GuiAuditExportMixin
from doc_anonymizer.gui_batch_preset_mixin import GuiBatchPresetMixin
from doc_anonymizer.gui_batch_summary_helper import (
    apply_batch_summary_payload,
    build_batch_summary_panel,
    handle_batch_summary_line,
)
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from doc_anonymizer.workspace_settings_store import WorkspaceSettingsManager


def _create_workspace_ini(root_dir: str, tokens: int = 60000, files: int = 10) -> str:
    """Crée un fichier config.ini isolé dans un répertoire temporaire."""
    ini_path: str = os.path.join(root_dir, "config.ini")
    os.makedirs(os.path.join(root_dir, "extracted_texts"), exist_ok=True)
    os.makedirs(os.path.join(root_dir, "anonymized_results"), exist_ok=True)
    os.makedirs(os.path.join(root_dir, "output_contacts"), exist_ok=True)
    os.makedirs(os.path.join(root_dir, "audits"), exist_ok=True)
    with open(ini_path, "w", encoding="utf-8") as f_out:
        f_out.write(
            "[paths]\n"
            "root_dir = .\n"
            "sources_dir = input_documents\n"
            "transcriptions_dir = extracted_texts\n"
            "results_dir = anonymized_results\n"
            "[anonymization]\n"
            f"max_batch_tokens = {tokens}\n"
            f"files_per_folder = {files}\n"
        )
    return ini_path


class TestLot5BBatchAndAuditNav(unittest.TestCase):
    """Vérifie le double plafond, le bilan des lots et la navigation Étape 7."""

    def test_double_ceiling_files_per_folder_and_summary(self) -> None:
        """Vérifie la création de batch_XX dès que le plafond de fichiers est atteint."""
        with tempfile.TemporaryDirectory() as tmp:
            ini_p: str = _create_workspace_ini(tmp, tokens=60000, files=2)
            cfg = PipelineConfig(ini_p)
            self.assertEqual(cfg.files_per_folder, 2)
            audit = AuditAndStateManager(cfg, ContactRulesLoader(cfg))
            mapper = SourceMappingManager(cfg)
            writer = AnonymizedBatchWriter(cfg, audit, mapper)
            for idx in range(5):
                writer.add_block(f"Contenu document {idx}\n", f"doc_{idx}.txt")
                writer.flush()
            batch_dirs = sorted(
                d for d in os.listdir(cfg.results_dir) if d.startswith("batch_")
            )
            self.assertEqual(batch_dirs, ["batch_01", "batch_02", "batch_03"])
            summary = writer.compute_batch_summary()
            self.assertEqual(summary["folders"], 3)
            self.assertEqual(summary["files"], 5)
            self.assertFalse(summary["fragmented"])

    def test_fragmentation_warning_when_pieces_exceed_token_budget(self) -> None:
        """Signale la fragmentation si la taille des pièces réduit les lots."""
        with tempfile.TemporaryDirectory() as tmp:
            ini_p: str = _create_workspace_ini(tmp, tokens=4000, files=10)
            cfg = PipelineConfig(ini_p)
            audit = AuditAndStateManager(cfg, ContactRulesLoader(cfg))
            mapper = SourceMappingManager(cfg)
            writer = AnonymizedBatchWriter(cfg, audit, mapper)
            large_text: str = "Mot " * 3800
            for idx in range(3):
                writer.add_block(large_text, f"grand_{idx}.txt")
                writer.flush()
            summary = writer.compute_batch_summary()
            self.assertEqual(summary["folders"], 3)
            self.assertEqual(summary["avg_files"], 1.0)
            self.assertTrue(summary["fragmented"])
    def test_settings_store_and_preset_mixin_sync_files_per_folder(self) -> None:
        """Synchronise le sélecteur Étape 6 (1, 5, 10, 20, 50, Illimité) avec INI."""
        with tempfile.TemporaryDirectory() as tmp:
            ini_p: str = _create_workspace_ini(tmp, tokens=60000, files=10)
            root = tk.Tcl()

            class _DummyPresetHost(GuiBatchPresetMixin):
                """Hôte minimal pour tester la synchronisation des sélecteurs."""

                def __init__(self) -> None:
                    self.current_ini_var = tk.StringVar(master=root, value=ini_p)
                    self.status_var = tk.StringVar(master=root, value="")
                    self.batch_preset_var = tk.StringVar(master=root, value="")
                    self.files_per_folder_var = tk.StringVar(master=root, value="10")

            host = _DummyPresetHost()
            host.files_per_folder_var.set("Illimité")
            host._on_files_per_folder_selected()
            loaded = WorkspaceSettingsManager.load_settings(ini_p)
            self.assertEqual(loaded["files_per_folder"], 0)
            host.files_per_folder_var.set("10")
            host._sync_batch_preset_from_ini(ini_p)
            self.assertEqual(host.files_per_folder_var.get(), "Illimité")

    def test_batch_summary_panel_and_audit_direct_navigation_alert(self) -> None:
        """Vérifie le bilan UI Étape 6 et l'alerte anti-oubli à l'Étape 7."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Environnement graphique Tk indisponible.")
        try:
            card = tk.Frame(root)
            host = type("_Host", (), {})()
            build_batch_summary_panel(host, card)
            handled: bool = handle_batch_summary_line(
                host,
                '[BATCH_SUMMARY] {"folders": 2, "files": 12, "avg_files": 6.0, '
                '"avg_tokens": 42000, "requested_files": 10, "fragmented": true}',
            )
            self.assertTrue(handled)
            self.assertIn("2 dossier(s)", host.batch_summary_var.get())
            self.assertIn("plafond demandé : 10", host.batch_warn_var.get())
            apply_batch_summary_payload(host, {})
            self.assertEqual(host.batch_summary_frame.winfo_manager(), "")

            class _AuditNavHost(GuiAuditExportMixin):
                """Hôte minimal pour vérifier les deux boutons de l'Étape 7."""

                def __init__(self) -> None:
                    self.pages_shown: list[str] = []
                    self.started_jobs: list[tuple[str, bool]] = []
                    self._audit_dirty_pending_reanon = True

                def _show_page(self, name: str) -> None:
                    self.pages_shown.append(name)

                def _start_job(self, mode: str, go_export_after: bool = False) -> None:
                    self.started_jobs.append((mode, go_export_after))

            nav = _AuditNavHost()
            with patch("tkinter.messagebox.askyesno", return_value=False) as mock_ask:
                nav._go_next_from_audit_direct()
                mock_ask.assert_called_once()
                self.assertEqual(nav.pages_shown, [])
            with patch("tkinter.messagebox.askyesno", return_value=True):
                nav._go_next_from_audit_direct()
                self.assertEqual(nav.pages_shown, ["export"])
            nav._audit_dirty_pending_reanon = True
            nav._apply_audit_and_go_export()
            self.assertFalse(nav._audit_dirty_pending_reanon)
            self.assertEqual(nav.started_jobs, [("reset_anonymize_only", True)])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
