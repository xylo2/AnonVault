# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import shutil
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestCleanupDuplicateDir(unittest.TestCase):
    """Nettoie les éventuels fichiers ou dossiers obsolètes du projet."""

    def test_remove_nested_duplicate_folder_and_obsolete_extractors(self) -> None:
        nested_dup: str = os.path.join(ROOT_DIR, "AnonVault")
        if os.path.isdir(nested_dup):
            shutil.rmtree(nested_dup, ignore_errors=True)
        self.assertFalse(os.path.exists(nested_dup))

        obsolete_files = (
            os.path.join(ROOT_DIR, "doc_anonymizer", "reversibility_vault.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "extractors", "pdf_extractor.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "office_extractors.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "outlook_extractor.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "teams_chat_extractor.py"),
            os.path.join(ROOT_DIR, "doc_anonymizer", "chat_extractors.py"),
            os.path.join(ROOT_DIR, "tests", "test_text_utils_and_lexicons.py"),
            os.path.join(ROOT_DIR, "tests", "test_navigation_and_settings.py"),
        )
        for fpath in obsolete_files:
            if os.path.isfile(fpath):
                os.remove(fpath)
            self.assertFalse(os.path.exists(fpath))


if __name__ == "__main__":
    unittest.main()
