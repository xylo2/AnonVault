# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires pour le masquage des données personnelles dans les journaux UI."""
import os
import tempfile
import unittest
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestTechnicalLogSanitizer(unittest.TestCase):
    """Vérifie l'anonymisation des logs techniques de l'Étape 6."""

    def test_sanitize_known_contacts_emails_phones_and_brackets(self) -> None:
        """Masque contacts connus, e-mails, téléphones, IBAN et noms entre crochets."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            mgr = WorkspaceManager(tmp_dir)
            ini_path: str = mgr.create_workspace("Affaire_Log_Test")
            paths = mgr.resolve_workspace_paths(ini_path)
            with open(paths["contacts_file"], "w", encoding="utf-8") as f_ct:
                f_ct.write(
                    "Utilisateur_A = Utilisateur A.\n"
                    "test1@exemple.invalid = Utilisateur A.\n"
                    "06 00 00 00 01 = Utilisateur A.\n"
                )
            sanitizer = TechnicalLogSanitizer(ini_path)
            raw_line: str = (
                "[1/3] Extrait : Courriel_Utilisateur_A_test1@exemple.invalid_"
                "06 00 00 00 01_[Personne_B]_FR7630006000011234567890189.txt"
            )
            cleaned: str = sanitizer.sanitize_line(raw_line)
            self.assertNotIn("Utilisateur_A", cleaned)
            self.assertNotIn("test1@exemple.invalid", cleaned)
            self.assertNotIn("06 00 00 00 01", cleaned)
            self.assertNotIn("Personne_B", cleaned)
            self.assertNotIn("FR7630006000011234567890189", cleaned)
            self.assertIn("Utilisateur A.", cleaned)
            self.assertIn("[IBAN_MASQUE]", cleaned)

    def test_sanitize_unknown_coordinates_and_nir(self) -> None:
        """Masque les coordonnées non répertoriées et les NIR dans les logs."""
        sanitizer = TechnicalLogSanitizer("")
        line: str = (
            "[AVERTISSEMENT] Fichier inconnu@exemple.invalid / +33 6 00 00 00 02 "
            "NIR 1 85 07 75 123 456 78"
        )
        cleaned: str = sanitizer.sanitize_line(line)
        self.assertNotIn("inconnu@exemple.invalid", cleaned)
        self.assertNotIn("+33 6 00 00 00 02", cleaned)
        self.assertNotIn("1 85 07 75 123 456 78", cleaned)
        self.assertIn("[EMAIL_MASQUE]", cleaned)
        self.assertIn("[TEL_MASQUE]", cleaned)
        self.assertIn("[NIR_MASQUE]", cleaned)


if __name__ == "__main__":
    unittest.main()
