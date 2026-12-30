# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier du cache disque de l'étape 2 et des archives mail."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.gui_tables_mixin import GuiTablesMixin
from doc_anonymizer.workspace_manager import WorkspaceManager


class _DummyVar:
    """Variable légère remplaçant tk.StringVar sans serveur X11."""

    def __init__(self, value: str = "") -> None:
        """Initialise la valeur interne."""
        self._val: str = value

    def get(self) -> str:
        """Retourne la valeur courante."""
        return self._val

    def set(self, value: str) -> None:
        """Met à jour la valeur courante."""
        self._val = value


class _HeadlessTablesHarness(GuiTablesMixin):
    """Harnais sans fenêtre Tk pour tester le chargement rapide du cache."""

    def __init__(self, workspaces_base_dir: str) -> None:
        """Initialise le contrôleur et les attributs attendus par le mixin."""
        self.controller = AnonymizerGuiController(workspaces_base_dir)
        self.current_ini_var = _DummyVar()  # type: ignore[assignment]
        self.status_var = _DummyVar()  # type: ignore[assignment]
        self.contact_filter_items = []
        self.contact_page_index = 0
        self._contacts_loading_ini = ""
        self._closing = False


class TestContactItemsCache(unittest.TestCase):
    """Vérifie le cache disque, son invalidation et la réouverture rapide."""

    def test_email_archive_cache_and_invalidation_on_new_source(self) -> None:
        """Restitue le cache si inchangé et l'invalide dès qu'une source arrive."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            mgr = WorkspaceManager(tmp_dir)
            ini_path = mgr.create_workspace("Dossier_Cache_Step2")
            paths = mgr.resolve_workspace_paths(ini_path)
            eml_path = os.path.join(paths["sources_dir"], "archive_test.eml")
            with open(eml_path, "w", encoding="utf-8") as f_eml:
                f_eml.write(
                    "From: Alice Test <alice@exemple.test>\nSubject: Test\n\nHi\n"
                )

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
                self.assertTrue(
                    any("Alice" in it["display_name"] for it in first_items)
                )

                second_items = importer.load_filter_items()
                self.assertEqual(mock_inspect.call_count, 1)
                self.assertEqual(len(second_items), len(first_items))

                csv_path = os.path.join(paths["input_contacts_dir"], "extra.csv")
                with open(csv_path, "w", encoding="utf-8") as f_csv:
                    f_csv.write("First Name,Last Name,E-mail 1 - Value\n")
                    f_csv.write("Bruno,Martin,bruno@exemple.test\n")
                refreshed_items = importer.load_filter_items()
                self.assertTrue(
                    any("Bruno" in it["display_name"] for it in refreshed_items)
                )
                self.assertEqual(mock_inspect.call_count, 1)

    def test_decisions_persist_across_cached_reopen_and_workspaces_isolate(
        self,
    ) -> None:
        """Applique les décisions tri-state sur cache et isole deux dossiers."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            harness = _HeadlessTablesHarness(tmp_dir)
            ini_a = harness.controller.create_workspace("Dossier_A")
            ini_b = harness.controller.create_workspace("Dossier_B")
            paths_a = harness.controller.resolve_workspace_paths(ini_a)
            paths_b = harness.controller.resolve_workspace_paths(ini_b)
            for p_dir, person in (
                (paths_a["input_contacts_dir"], "Camille,Durand,camille@exemple.test"),
                (paths_b["input_contacts_dir"], "David,Leroy,david@exemple.test"),
            ):
                csv_p = os.path.join(p_dir, "contacts.csv")
                with open(csv_p, "w", encoding="utf-8") as f_c:
                    f_c.write("First Name,Last Name,E-mail 1 - Value\n" + person + "\n")

            items_a = harness.controller.load_contact_filter_items(ini_a)
            items_b = harness.controller.load_contact_filter_items(ini_b)
            self.assertTrue(any("Camille" in it["display_name"] for it in items_a))
            self.assertFalse(any("Camille" in it["display_name"] for it in items_b))

            for it in items_a:
                if "Camille" in it["display_name"]:
                    it["decision"] = "ignore"
            harness.controller.save_contact_filter_selection(ini_a, items_a)

            harness.current_ini_var.set(ini_a)
            harness.contact_filter_items = []
            self.assertTrue(harness._try_fast_load_cached_contacts(ini_a))
            camille_row = next(
                it
                for it in harness.contact_filter_items
                if "Camille" in it["display_name"]
            )
            self.assertEqual(camille_row["decision"], "ignore")
