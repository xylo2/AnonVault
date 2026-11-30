# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur les cas limites du lecteur CSV (couples, inversions)."""

import os
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
sys.path.insert(0, os.path.join(os.path.dirname(ROOT_DIR), "ContactsNormalizer", "src"))

from contact_normalizer.config_manager import ContactsConfig
from contact_normalizer.csv_reader import GoogleContactsReader


class TestExtractorsAndEdgeCases(unittest.TestCase):
    """Valide les cas limites du lecteur CSV (couples, inversions, e-mails collés)."""

    def test_csv_reader_inversions_and_couples(self) -> None:
        """Vérifie la correction automatique Nom/Prénom inversés et les contacts couples."""
        with tempfile.TemporaryDirectory(prefix="test_csv_edge_") as tmp_dir:
            prenoms_path: str = os.path.join(tmp_dir, "prenoms.txt")
            with open(prenoms_path, "w", encoding="utf-8") as f_fn:
                f_fn.write("jean\nmarie\nsophie\n")

            csv_path: str = os.path.join(tmp_dir, "contacts.csv")
            with open(csv_path, "w", encoding="utf-8-sig", newline="") as f_csv:
                f_csv.write(
                    "First Name;Last Name;E-mail 1 - Value\n"
                    "Dupont;Jean;jean.dupont@exemple.fr\n"
                    "Jean - Marie;Dupont - Martin;famille@exemple.fr\n"
                    ";;sophie.leroy@exemple.fr\n"
                )

            cfg_path: str = os.path.join(tmp_dir, "config.ini")
            with open(cfg_path, "w", encoding="utf-8") as f_cfg:
                f_cfg.write("[files]\nfirst_names_file = prenoms.txt\n")

            reader = GoogleContactsReader(ContactsConfig(cfg_path))
            pairs = dict(reader.parse_file(csv_path))

            self.assertEqual(pairs.get("jean.dupont@exemple.fr"), "Jean Dupont")
            self.assertEqual(pairs.get("famille@exemple.fr"), "Jean Dupont et Marie Martin")
            self.assertEqual(pairs.get("sophie.leroy@exemple.fr"), "Sophie Leroy")


if __name__ == "__main__":
    unittest.main()
