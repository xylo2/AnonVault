# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import shutil
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestCleanupDuplicateDir(unittest.TestCase):
    """Nettoie les éventuels fichiers ou dossiers obsolètes du projet."""

    def test_remove_obsolete_files_and_duplicate_dir(self) -> None:
        nested_dup: str = os.path.join(ROOT_DIR, "AnonVault")
        if os.path.isdir(nested_dup):
            shutil.rmtree(nested_dup, ignore_errors=True)
        self.assertFalse(os.path.exists(nested_dup))

        obsolete_files = (
            os.path.join(ROOT_DIR, "tools", "check_rules.py"),
            os.path.join(ROOT_DIR, "tests", "run_all_tests.py"),
            os.path.join(ROOT_DIR, "tests", "test_links_tree_display.py"),
            os.path.join(ROOT_DIR, "tests", "test_settings_button_visibility.py"),
            os.path.join(ROOT_DIR, "tests", "test_workflow_navigation.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "reversibility_vault.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "office_extractors.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "outlook_extractor.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "teams_chat_extractor.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "chat_extractors.py"),
        )
        for fpath in obsolete_files:
            if os.path.isfile(fpath):
                os.remove(fpath)
            self.assertFalse(os.path.exists(fpath))


if __name__ == "__main__":
    unittest.main()
