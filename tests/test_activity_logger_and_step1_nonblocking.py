# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires du journal local anonymisé et de l'Étape 1 non bloquante."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.app_activity_logger import AppActivityLogger
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestActivityLoggerAndStep1NonBlocking(unittest.TestCase):
    """Vérifie la journalisation anonymisée sur disque et l'Étape 1 sans SHA."""

    def test_activity_logger_writes_sanitized_log_and_rotates(self) -> None:
        """Écrit des traces anonymisées dans audits/anonvault_activity.log."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws_mgr = WorkspaceManager(tmp_dir)
            ini_path: str = ws_mgr.create_workspace("Dossier_Logs_Test")
            paths = ws_mgr.resolve_workspace_paths(ini_path)
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                f_m.write("Jean Dupont = Jean D.\n")
            AppActivityLogger.invalidate_sanitizer(ini_path)
            log_path: str = AppActivityLogger.log_event(
                tmp_dir,
                "ETAPE_1",
                "Ajout du dossier de Jean Dupont (06 11 22 33 44).",
                ini_path=ini_path,
            )
            self.assertTrue(os.path.isfile(log_path))
            with open(log_path, "r", encoding="utf-8") as f_log:
                content: str = f_log.read()
            self.assertNotIn("Jean Dupont", content)
            self.assertNotIn("06 11 22 33 44", content)
            with open(log_path, "a", encoding="utf-8") as f_big:
                f_big.write("X" * (AppActivityLogger._MAX_BYTES + 100))
            AppActivityLogger.log_event(
                tmp_dir, "ETAPE_1", "Nouvelle ligne après rotation.", ini_path=ini_path
            )
            self.assertTrue(os.path.isfile(log_path + ".prev"))
            with patch("os.startfile", create=True), patch("subprocess.Popen"):
                opened: str = AppActivityLogger.open_log_file(
                    tmp_dir, ini_path=ini_path
                )
            self.assertEqual(os.path.realpath(log_path), opened)
    def test_step1_scan_does_not_compute_sha256_on_linked_files(self) -> None:
        """L'Étape 1 ne déclenche aucun calcul SHA-256 sur les sources liées."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws_mgr = WorkspaceManager(tmp_dir)
            ini_path: str = ws_mgr.create_workspace("Dossier_Gros_Fichiers")
            ext_dir: str = os.path.join(tmp_dir, "nas_simule")
            os.makedirs(ext_dir, exist_ok=True)
            big_pst: str = os.path.join(ext_dir, "archive.pst")
            with open(big_pst, "wb") as f_pst:
                f_pst.write(b"PST_DATA" * 1024)
            paths = ws_mgr.resolve_workspace_paths(ini_path)
            LinkedSourcesManager(paths["workspace_root"]).add_links(
                [ext_dir], storage_label="Réseau (nas)"
            )
            with patch.object(
                DuplicateFilesManager,
                "compute_sha256",
                side_effect=AssertionError("SHA-256 interdit à l'Étape 1"),
            ):
                moved_c, moved_s, dups = ws_mgr.scan_workspace_step1(ini_path)
            self.assertEqual(0, moved_c)
            self.assertEqual(0, moved_s)
            self.assertEqual([], dups)
