# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests du cache disque de l'étape 2 et de l'indexation des archives mail."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.workspace_manager import WorkspaceManager
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestContactItemsCache(unittest.TestCase):
    """Vérifie le chargement instantané à la réouverture d'un dossier inchangé."""

    def test_email_archive_cache_and_step2_fast_reopen(self) -> None:
        """Évite de re-parcourir les archives mail et contacts si inchangés."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            mgr = WorkspaceManager(tmp_dir)
            ini_path = mgr.create_workspace("Dossier_Cache_Step2")
            paths = mgr.resolve_workspace_paths(ini_path)
            eml_path = os.path.join(paths["sources_dir"], "archive_test.eml")
            with open(eml_path, "w", encoding="utf-8") as f_eml:
                f_eml.write("From: Alice Test <alice@exemple.test>\nSubject: Test\n\nHi\n")

            fake_meta = {
                "platform": "Email",
                "contacts": {"alice@exemple.test": "Alice Test"},
                "threads": [],
                "total_messages": 1,
            }
            with patch.object(
                DocumentExtractor, "inspect_email_archive", return_value=fake_meta
            ) as mock_inspect:
                importer = ContactCatalogImporter(paths, ini_path)
                first_items = importer.load_filter_items()
                self.assertEqual(mock_inspect.call_count, 1)
                self.assertTrue(any("Alice" in it["display_name"] for it in first_items))

                # Réouverture : ni l'archive mail ni les fiches ne sont recalculées
                with patch.object(
                    importer, "_build_items_from_disk", side_effect=AssertionError("rebuild")
                ):
                    second_items = importer.load_filter_items()
                self.assertEqual(mock_inspect.call_count, 1)
                self.assertEqual(len(second_items), len(first_items))
    def test_gui_step2_uses_fast_disk_cache_without_bg_thread(self) -> None:
        """Vérifie que l'UI de l'étape 2 restitue le cache disque immédiatement."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            app = acquire_shared_gui_app(tmp_dir)
            try:
                ini_path = app.controller.create_workspace("Dossier_Gui_Cache")
                paths = app.controller.resolve_workspace_paths(ini_path)
                csv_path = os.path.join(paths["input_contacts_dir"], "contacts.csv")
                with open(csv_path, "w", encoding="utf-8") as f_csv:
                    f_csv.write("First Name,Last Name,E-mail 1 - Value\n")
                    f_csv.write("Camille,Durand,camille@exemple.test\n")

                # Alimente le cache disque une première fois
                app.controller.load_contact_filter_items(ini_path)

                # Simule une réouverture en mode asynchrone réel
                app.current_ini_var.set(ini_path)
                app._force_async_bg = True
                app._contacts_loading_ini = ""
                with patch.object(
                    app, "_start_contact_bg_loader", side_effect=AssertionError("bg_started")
                ):
                    app._refresh_contact_filter_list()

                self.assertTrue(
                    any("Camille" in it["display_name"] for it in app.contact_filter_items)
                )
            finally:
                app._force_async_bg = False
                release_shared_gui_app(app)
