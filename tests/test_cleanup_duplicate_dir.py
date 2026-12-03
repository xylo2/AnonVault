# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Vérifie en lecture seule l'absence de dossiers dupliqués et de modules obsolètes."""

import os
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestRepositoryStructureCleanliness(unittest.TestCase):
    """Contrôle qu'aucun fichier ou dossier obsolète ne subsiste dans l'arborescence."""

    def test_no_nested_duplicate_dir_or_legacy_modules(self) -> None:
        self.assertFalse(os.path.exists(os.path.join(ROOT_DIR, "AnonVault")))
        obsolete_rel_paths = (
            "tools/check_rules.py",
            "tests/run_all_tests.py",
            "tests/test_links_tree_display.py",
            "tests/test_settings_button_visibility.py",
            "tests/test_workflow_navigation.py",
            "doc_anonymizer/reversibility_vault.py",
            "doc_anonymizer/office_extractors.py",
            "doc_anonymizer/outlook_extractor.py",
            "doc_anonymizer/teams_chat_extractor.py",
            "doc_anonymizer/chat_extractors.py",
        )
        for rel_p in obsolete_rel_paths:
            self.assertFalse(
                os.path.exists(os.path.join(ROOT_DIR, rel_p)),
                f"Fichier obsolète détecté : {rel_p}",
            )


if __name__ == "__main__":
    unittest.main()
