# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le renommage de contacts et les actions de désanonymisation."""

import json
import os
import tempfile
import unittest
from doc_anonymizer.gui_controller import AnonymizerGuiController


class TestContactRenameAndDeanonActions(unittest.TestCase):
    """Vérifie la propagation du renommage de contact et l'archivage IA."""

    def test_rename_contact_updates_rules_and_decisions_json(self) -> None:
        """Renommer un contact met à jour contacts.txt, contacts_manuels et decisions."""
        with tempfile.TemporaryDirectory() as tmp_d:
            os.makedirs(os.path.join(tmp_d, "data"), exist_ok=True)
            for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
                with open(os.path.join(tmp_d, "data", fn), "w", encoding="utf-8") as f_d:
                    f_d.write("# Data\n")
            ctrl = AnonymizerGuiController(tmp_d)
            ini_p: str = ctrl.create_workspace("Affaire_Rename")
            paths = ctrl.resolve_workspace_paths(ini_p)

            with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
                f_c.write(
                    "Camille Dupont = Camille D.\n"
                    "06 00 00 00 01 = Camille D.\n"
                )
            dec_p: str = os.path.join(paths["contacts_dir"], "contacts_decisions.json")
            with open(dec_p, "w", encoding="utf-8") as f_dec:
                json.dump({"camille dupont": "keep"}, f_dec)

            item = {
                "display_name": "Camille Dupont",
                "alias": "Camille D.",
                "identifiers": ["06 00 00 00 01"],
            }
            renamed: str = ctrl.rename_contact_item(ini_p, item, "Camille Valmont")
            self.assertEqual(renamed, "Camille Valmont")

            with open(paths["contacts_file"], "r", encoding="utf-8") as f_c2:
                ct_after: str = f_c2.read()
            self.assertIn("Camille Valmont = Camille V.", ct_after)
            self.assertIn("06 00 00 00 01 = Camille V.", ct_after)

            with open(dec_p, "r", encoding="utf-8") as f_dec2:
                decs_after = json.load(f_dec2)
            self.assertEqual(decs_after.get("camille valmont"), "keep")
            self.assertNotIn("camille dupont", decs_after)
