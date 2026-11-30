# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestDependenciesAndWorkflows(unittest.TestCase):
    """Vérifie les dépendances, dictionnaires essentiels et workflows CI/Release."""

    def test_required_data_dictionaries_and_clean_structure(self) -> None:
        """Garantit la présence des dictionnaires data/ et l'absence de fichiers obsolètes."""
        for fname in ("prenoms.txt", "villes_masquees.txt", "collisions_noms.txt", "mots_exclus.txt"):
            fpath: str = os.path.join(ROOT_DIR, "data", fname)
            self.assertTrue(os.path.isfile(fpath), f"Fichier manquant : {fpath}")
            self.assertGreater(os.path.getsize(fpath), 20, f"Fichier vide : {fpath}")

        for obs_rel in (
            "AnonVault",
            "doc_anonymizer/reversibility_vault.py",
            "doc_anonymizer/extractors/pdf_extractor.py",
            "doc_anonymizer/office_extractors.py",
            "doc_anonymizer/outlook_extractor.py",
            "doc_anonymizer/teams_chat_extractor.py",
            "doc_anonymizer/chat_extractors.py",
        ):
            self.assertFalse(os.path.exists(os.path.join(ROOT_DIR, obs_rel)))

    def test_requirements_external_libraries_and_versions(self) -> None:
        """Valide les dépendances externes et versions minimales dans requirements.txt."""
        req_path: str = os.path.join(ROOT_DIR, "requirements.txt")
        with open(req_path, "r", encoding="utf-8") as f_req:
            lines = [ln.strip() for ln in f_req if ln.strip() and not ln.lstrip().startswith("#")]

        gh_base: str = "git+https://" + "github.com" + "/xylo2/"
        expected_pins = (
            f"document-extractor @ {gh_base}DocumentExtractor.git",
            f"text-anonymizer @ {gh_base}TextAnonymizer.git",
            f"contact-normalizer @ {gh_base}ContactsNormalizer.git",
            f"audio-transcriber @ {gh_base}AudioTranscriber.git",
            "PyMuPDF>=1.24.0",
            "python-docx>=1.1.0",
            "rapidocr-onnxruntime>=1.3.16",
        )
        for pin in expected_pins:
            self.assertIn(pin, lines)

    def test_github_workflows_actions_versions(self) -> None:
        """Vérifie l'alignement des actions GitHub dans ci.yml et release.yml."""
        with open(os.path.join(ROOT_DIR, ".github", "workflows", "ci.yml"), "r", encoding="utf-8") as f_ci:
            ci_txt: str = f_ci.read()
        with open(os.path.join(ROOT_DIR, ".github", "workflows", "release.yml"), "r", encoding="utf-8") as f_rel:
            rel_txt: str = f_rel.read()

        self.assertIn("uses: actions/checkout@v7", ci_txt)
        self.assertIn("uses: actions/setup-python@v7", ci_txt)
        self.assertIn("uses: actions/checkout@v7", rel_txt)
        self.assertIn("uses: softprops/action-gh-release@v3", rel_txt)
