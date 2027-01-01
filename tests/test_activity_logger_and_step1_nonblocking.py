# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires du journal local anonymisé et de l'Étape 1 non bloquante."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.app_activity_logger import AppActivityLogger
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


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
            with patch.object(AppActivityLogger, "_MAX_BYTES", 64):
                AppActivityLogger.log_event(
                    tmp_dir,
                    "ETAPE_1",
                    "Nouvelle ligne après dépassement de taille.",
                    ini_path=ini_path,
                )
            self.assertTrue(os.path.isfile(log_path + ".prev"))
            with patch("os.startfile", create=True), patch("subprocess.Popen"):
                opened: str = AppActivityLogger.open_log_file(
                    tmp_dir, ini_path=ini_path
                )
            self.assertEqual(os.path.realpath(log_path), opened)
    def test_activity_logger_sanitizes_exception_traceback(self) -> None:
        """Masque les identités et coordonnées jusque dans les tracebacks."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws_mgr = WorkspaceManager(tmp_dir)
            ini_path: str = ws_mgr.create_workspace("Dossier_Erreur_Test")
            paths = ws_mgr.resolve_workspace_paths(ini_path)
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                f_m.write("Marie Curie = Marie C.\n")
            AppActivityLogger.invalidate_sanitizer(ini_path)
            try:
                raise RuntimeError("Échec lecture pour Marie Curie (07 99 88 77 66)")
            except RuntimeError as err:
                log_path: str = AppActivityLogger.log_event(
                    tmp_dir,
                    "ETAPE_1",
                    "Incident d'accès réseau",
                    level="ERROR",
                    ini_path=ini_path,
                    exc=err,
                )
            with open(log_path, "r", encoding="utf-8") as f_log:
                content: str = f_log.read()
            self.assertIn("[ERROR] [ETAPE_1]", content)
            self.assertIn("RuntimeError", content)
            self.assertNotIn("Marie Curie", content)
            self.assertNotIn("07 99 88 77 66", content)

    def test_step1_scan_and_gui_open_do_not_block_on_network_links(self) -> None:
        """L'Étape 1 ne calcule aucun SHA-256 ni os.path.exists sur le thread UI."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ws_mgr = WorkspaceManager(tmp_dir)
            ini_path: str = ws_mgr.create_workspace("Dossier_Gros_Fichiers")
            ext_dir: str = os.path.join(tmp_dir, "nas_simule")
            os.makedirs(ext_dir, exist_ok=True)
            with open(os.path.join(ext_dir, "archive.pst"), "wb") as f_pst:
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
            self.assertEqual((0, 0, []), (moved_c, moved_s, dups))
            try:
                app = acquire_shared_gui_app(tmp_dir)
            except tk.TclError as exc:
                self.skipTest(f"Environnement headless : {exc}")
                return
            try:
                app._force_async_bg = True
                app.current_ini_var.set(ini_path)
                orig_exists = os.path.exists

                def _guard_exists(target: str) -> bool:
                    if os.path.normcase(str(target)) == os.path.normcase(ext_dir):
                        raise AssertionError("os.path.exists interdit sur le thread UI")
                    return orig_exists(target)

                with patch("os.path.exists", side_effect=_guard_exists), patch(
                    "threading.Thread"
                ):
                    app._refresh_workspace_counters()
                rows = app.links_tree.get_children()
                self.assertEqual(len(rows), 1)
                vals = app.links_tree.item(next(iter(rows)), "values")
                self.assertEqual("⏳ Lié", next(iter(vals)))
            finally:
                app._force_async_bg = False
                release_shared_gui_app(app)
