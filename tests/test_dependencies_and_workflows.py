# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestDependenciesAndWorkflows(unittest.TestCase):
    """Vérifie les dépendances, dictionnaires essentiels et workflows CI/Release."""

    def test_required_data_dictionaries_and_clean_structure(self) -> None:
        """Garantit la présence des dictionnaires data/ et l'absence de fichiers obsolètes."""
        for fname in (
            "prenoms.txt",
            "villes_masquees.txt",
            "collisions_noms.txt",
            "mots_exclus.txt",
        ):
            fpath: str = os.path.join(ROOT_DIR, "data", fname)
            self.assertTrue(os.path.isfile(fpath), f"Fichier manquant : {fpath}")
            self.assertGreater(os.path.getsize(fpath), 20, f"Fichier vide : {fpath}")

        self.assertFalse(os.path.exists(os.path.join(ROOT_DIR, "AnonVault")))
        self.assertFalse(os.path.exists(os.path.join(ROOT_DIR, "doc_anonymizer", "reversibility_vault.py")))

    def test_requirements_minimum_versions(self) -> None:
        """Valide les contraintes minimales mises à jour dans requirements.txt."""
        req_path: str = os.path.join(ROOT_DIR, "requirements.txt")
        with open(req_path, "r", encoding="utf-8") as f_req:
            lines = [
                ln.strip()
                for ln in f_req
                if ln.strip() and not ln.lstrip().startswith("#")
            ]

        ta_pkg_url: str = "git+https://" + "github.com" + "/xylo2/TextAnonymizer.git"
        expected_pins = (
            "pytesseract>=0.3.13",
            'scipy>=1.11.1,<1.16; python_version < "3.11"',
            'scipy>=1.16.0,<1.18; python_version == "3.11"',
            'scipy>=1.18.1; python_version >= "3.12"',
            "python-docx>=1.2.0",
            "libpff-python>=20261030",
            ta_pkg_url,
        )
        for pin in expected_pins:
            self.assertIn(pin, lines)

    def test_github_workflows_actions_versions(self) -> None:
        """Vérifie l'alignement des actions GitHub dans ci.yml et release.yml."""
        ci_path: str = os.path.join(ROOT_DIR, ".github", "workflows", "ci.yml")
        rel_path: str = os.path.join(ROOT_DIR, ".github", "workflows", "release.yml")

        with open(ci_path, "r", encoding="utf-8") as f_ci:
            ci_txt: str = f_ci.read()
        with open(rel_path, "r", encoding="utf-8") as f_rel:
            rel_txt: str = f_rel.read()

        self.assertIn("uses: actions/checkout@v7", ci_txt)
        self.assertIn("uses: actions/setup-python@v7", ci_txt)
        self.assertRegex(ci_txt, r'python-version:\s*"3\.11"')
        self.assertIn("uses: actions/checkout@v7", rel_txt)
        self.assertIn("uses: softprops/action-gh-release@v3", rel_txt)


if __name__ == "__main__":
    unittest.main()
