# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le masquage des données personnelles dans les journaux UI."""

import os
import tempfile
import unittest
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestTechnicalLogSanitizer(unittest.TestCase):
    """Vérifie l'anonymisation des logs techniques et la fusion des 4 carnets."""

    def test_sanitize_all_workspace_rule_files_and_formats(self) -> None:
        """Charge les 4 fichiers de règles du workspace et masque identités et NIR."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            mgr = WorkspaceManager(tmp_dir)
            ini_path: str = mgr.create_workspace("Affaire_Log_Test")
            paths = mgr.resolve_workspace_paths(ini_path)
            ws_dir: str = paths["workspace_root"]
            with open(paths["contacts_file"], "w", encoding="utf-8") as f_ct:
                f_ct.write(
                    "Utilisateur_A = Utilisateur A.\n"
                    "test1@exemple.invalid = Utilisateur A.\n"
                    "06 00 00 00 01 = Utilisateur A.\n"
                )
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_man:
                f_man.write("Camille Dupont = Camille D.\n")
            with open(
                os.path.join(ws_dir, "contacts", "discovered_email_contacts.txt"),
                "w",
                encoding="utf-8",
            ) as f_de:
                f_de.write("contact.externe@exemple.invalid = Contact_Mail_001\n")
            with open(
                os.path.join(ws_dir, "contacts", "discovered_chat_contacts.txt"),
                "w",
                encoding="utf-8",
            ) as f_dc:
                f_dc.write("Interlocuteur_Chat = Interlocuteur C.\n")

            sanitizer = TechnicalLogSanitizer(ini_path)
            raw_line: str = (
                "[1/3] Camille Dupont / Utilisateur_A / Interlocuteur_Chat "
                "(test1@exemple.invalid / contact.externe@exemple.invalid / "
                "06 00 00 00 01) [Personne_B] "
                "FR7630006000011234567890189 NIR 1 85 07 75 123 456 78.txt"
            )
            cleaned: str = sanitizer.sanitize_line(raw_line)
            for forbidden in (
                "Camille Dupont",
                "Utilisateur_A",
                "Interlocuteur_Chat",
                "test1@exemple.invalid",
                "contact.externe@exemple.invalid",
                "06 00 00 00 01",
                "Personne_B",
                "FR7630006000011234567890189",
                "1 85 07 75 123 456 78",
            ):
                self.assertNotIn(forbidden, cleaned)
            for expected in (
                "Camille D.",
                "Utilisateur A.",
                "Interlocuteur C.",
                "Contact_Mail_001",
                "[Personne B.]",
                "[IBAN_MASQUE]",
                "[NIR_MASQUE]",
            ):
                self.assertIn(expected, cleaned)

    def test_sanitize_unknown_coordinates_and_empty_ini(self) -> None:
        """Masque les coordonnées hors carnet et tolère l'absence de fichier INI."""
        sanitizer = TechnicalLogSanitizer("")
        line: str = (
            "[AVERTISSEMENT] inconnu@exemple.invalid / +33 6 00 00 00 02 "
            "NIR 2 90 11 69 987 654 32"
        )
        cleaned: str = sanitizer.sanitize_line(line)
        self.assertIn("[EMAIL_MASQUE]", cleaned)
        self.assertIn("[TEL_MASQUE]", cleaned)
        self.assertIn("[NIR_MASQUE]", cleaned)


if __name__ == "__main__":
    unittest.main()
