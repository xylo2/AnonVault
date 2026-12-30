# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Contrôle les dépendances, dictionnaires, workflows CI et propreté du dépôt."""

import os
import re
import unittest
from text_anonymizer.config import AnonymizerConfig

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestDependenciesAndWorkflows(unittest.TestCase):
    """Vérifie les dépendances, dictionnaires essentiels et workflows CI/Release."""

    def test_required_data_dictionaries_and_clean_structure(self) -> None:
        """Garantit les lexiques via text_anonymizer et l'absence de reliquats."""
        core_cfg = AnonymizerConfig()
        for fpath in (
            core_cfg.first_names_file,
            core_cfg.locations_file,
            core_cfg.surname_collisions_file,
            core_cfg.excluded_words_file,
        ):
            self.assertTrue(os.path.isfile(fpath), f"Fichier manquant : {fpath}")
            self.assertGreater(os.path.getsize(fpath), 20, f"Fichier vide : {fpath}")

        obsolete_rel_paths = (
            "AnonVault",
            "data",
            "doc_anonymizer/ai_followup_prompt.py",
            "tools/check_rules.py",
            "tests/run_all_tests.py",
            "tests/test_links_tree_display.py",
            "tests/test_settings_button_visibility.py",
            "tests/test_workflow_navigation.py",
            "tests/test_watch_clipboard.py",
            "tests/test_cleanup_duplicate_dir.py",
            "tests/test_boost_coverage_85.py",
            "tests/test_boost_global_coverage.py",
            "tests/test_coverage_floor_85.py",
            "doc_anonymizer/reversibility_vault.py",
            "doc_anonymizer/extractors/pdf_extractor.py",
            "doc_anonymizer/office_extractors.py",
            "doc_anonymizer/outlook_extractor.py",
            "doc_anonymizer/teams_chat_extractor.py",
            "doc_anonymizer/chat_extractors.py",
            "tools/check_code_rules.py",
            "tools/fix_docs_and_svg_urls.py",
            "doc_anonymizer/deanon_vault.py",
            "doc_anonymizer/residual_name_scanner.py",
            "doc_anonymizer/contact_grouping_service.py",
            "doc_anonymizer/gui_widgets.py",
            "doc_anonymizer/gui_dropdown.py",
            "doc_anonymizer/gui_startup_error.py",
            "doc_anonymizer/power_manager.py",
            "doc_anonymizer/sibling_bootstrap.py",
        )
        for obs_rel in obsolete_rel_paths:
            self.assertFalse(
                os.path.exists(os.path.join(ROOT_DIR, obs_rel)),
                f"Fichier obsolète détecté : {obs_rel}",
            )
    def test_requirements_external_libraries_and_versions(self) -> None:
        """Valide les dépendances externes et paquets requis dans requirements.txt."""
        req_path: str = os.path.join(ROOT_DIR, "requirements.txt")
        with open(req_path, "r", encoding="utf-8") as f_req:
            lines = [
                ln.strip()
                for ln in f_req
                if ln.strip() and not ln.lstrip().startswith("#")
            ]

        gh_base: str = "git+https://" + "github.com" + "/xylo2/"
        expected_pins = (
            f"document-extractor @ {gh_base}DocumentExtractor.git",
            f"text-anonymizer @ {gh_base}TextAnonymizer.git",
            f"contact-normalizer @ {gh_base}ContactsNormalizer.git",
            f"audio-transcriber @ {gh_base}AudioTranscriber.git",
        )
        for pin in expected_pins:
            self.assertIn(pin, lines)

        pkg_names = {re.split(r"[><=!\s@]", ln, maxsplit=1)[0] for ln in lines}
        for required_pkg in ("PyMuPDF", "python-docx", "openpyxl", "python-pptx"):
            self.assertIn(required_pkg, pkg_names)

    def test_github_workflows_actions_versions(self) -> None:
        """Vérifie l'alignement des actions GitHub dans ci.yml et release.yml."""
        ci_p: str = os.path.join(ROOT_DIR, ".github", "workflows", "ci.yml")
        rel_p: str = os.path.join(ROOT_DIR, ".github", "workflows", "release.yml")
        with open(ci_p, "r", encoding="utf-8") as f_ci:
            ci_txt: str = f_ci.read()
        with open(rel_p, "r", encoding="utf-8") as f_rel:
            rel_txt: str = f_rel.read()

        self.assertIn("uses: actions/checkout@v7", ci_txt)
        self.assertIn("uses: actions/setup-python@v7", ci_txt)
        self.assertIn("uses: actions/upload-artifact@v7", ci_txt)
        self.assertIn("uses: actions/checkout@v7", rel_txt)
        self.assertIn("uses: softprops/action-gh-release@v3", rel_txt)


if __name__ == "__main__":
    unittest.main()
