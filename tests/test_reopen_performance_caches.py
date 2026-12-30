# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de réutilisation des caches à la réouverture et du verrou anti-double-scan."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager


class TestReopenPerformanceCaches(unittest.TestCase):
    """Vérifie l'absence de recalcul lors de la réouverture d'un dossier volumineux."""

    def setUp(self) -> None:
        """Prépare un environnement temporaire isolé."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_reopen_caches_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)
        LinkedSourcesManager._MEMORY_CACHE.clear()

    def tearDown(self) -> None:
        """Nettoie le répertoire temporaire."""
        LinkedSourcesManager._MEMORY_CACHE.clear()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_chat_and_linked_caches_skip_reparse_on_reopen(self) -> None:
        """Vérifie que .chats_filter_cache.json et .linked_files_cache.json évitent tout re-scan."""
        ini_p: str = self.ctrl.create_workspace("Dossier_Volumineux")
        paths = self.ctrl.resolve_workspace_paths(ini_p)

        ext_dir: str = os.path.join(self.tmp_root, "archive_externe")
        os.makedirs(ext_dir, exist_ok=True)
        wa_file: str = os.path.join(ext_dir, "Discussion_Claire.txt")
        with open(wa_file, "w", encoding="utf-8") as f_w:
            f_w.write(
                "12/06/2024, 10:00 - Utilisateur_A: Bonjour\n"
                "12/06/2024, 10:01 - Contact_Test_1: Salut\n"
            )
        doc_file: str = os.path.join(ext_dir, "note_01.txt")
        with open(doc_file, "w", encoding="utf-8") as f_n:
            f_n.write("Document de référence.\n")

        self.ctrl.register_or_copy_sources(ini_p, [ext_dir], copy_external=False)

        mgr_1 = LinkedSourcesManager(paths["workspace_root"])
        files_1, _ = mgr_1.expand_linked_files(set())
        self.assertEqual(len(files_1), 2)
        self.assertTrue(os.path.isfile(mgr_1.cache_file))

        LinkedSourcesManager._MEMORY_CACHE.clear()
        with patch(
            "os.walk", side_effect=AssertionError("os.walk ne doit pas être rappelé")
        ):
            mgr_2 = LinkedSourcesManager(paths["workspace_root"])
            files_2, _ = mgr_2.expand_linked_files(set())
            self.assertEqual(files_2, files_1)

        importer = ContactCatalogImporter(paths, ini_p)
        chat_mgr = ChatFilterManager(paths, importer)
        items_1 = chat_mgr.load_conversation_filter_items()
        self.assertEqual(len(items_1), 1)
        self.assertTrue(os.path.isfile(chat_mgr.cache_file))

        with patch.object(
            ChatFilterManager,
            "_inspect_chat_metadata",
            side_effect=AssertionError(
                "_inspect_chat_metadata ne doit pas être rappelé"
            ),
        ):
            items_2 = chat_mgr.load_conversation_filter_items()
            self.assertEqual(len(items_2), 1)
            self.assertEqual(
                next(iter(items_2))["conversation"],
                next(iter(items_1))["conversation"],
            )


if __name__ == "__main__":
    unittest.main()
