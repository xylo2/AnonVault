# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour le renommage de contacts et les actions de désanonymisation."""

import json
import os
import tempfile
import tkinter as tk
import unittest
from doc_anonymizer.gui_controller import AnonymizerGuiController
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestContactRenameAndDeanonActions(unittest.TestCase):
    """Vérifie la propagation du renommage de contact et le choix d'alternatives IA."""

    def test_rename_contact_updates_rules_and_decisions_json(self) -> None:
        """Renommer un contact met à jour contacts.txt, contacts_manuels et decisions."""
        with tempfile.TemporaryDirectory() as tmp_d:
            os.makedirs(os.path.join(tmp_d, "data"), exist_ok=True)
            for fn in (
                "mots_exclus.txt",
                "prenoms.txt",
                "collisions_noms.txt",
                "villes_masquees.txt",
            ):
                with open(
                    os.path.join(tmp_d, "data", fn), "w", encoding="utf-8"
                ) as f_d:
                    f_d.write("# Data\n")
            ctrl = AnonymizerGuiController(tmp_d)
            ini_p: str = ctrl.create_workspace("Affaire_Rename")
            paths = ctrl.resolve_workspace_paths(ini_p)

            with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
                f_c.write("Camille Dupont = Camille D.\n06 00 00 00 01 = Camille D.\n")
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

    def test_deanon_alternative_picker_updates_proposal_and_row(self) -> None:
        """Choisir une alternative dans le menu déroulant active la substitution."""
        with tempfile.TemporaryDirectory() as tmp_d:
            try:
                app = acquire_shared_gui_app(tmp_d)
            except tk.TclError as exc:
                self.skipTest(f"Environnement headless : {exc}")
                return
            try:
                app._show_page("deanon")
                app.deanon_proposals = [
                    {
                        "token": "Camille D.",
                        "proposed": "",
                        "alternatives": ["Camille Dupont", "Camille Durand"],
                        "status": "Ambigu (2 correspondances)",
                        "count": 2,
                        "context": "...Camille D. confirme...",
                        "apply": False,
                    }
                ]
                app._render_deanon_tree()
                app.deanon_tree.selection_set(("0",))
                app.deanon_alt_var.set("Camille Durand")
                app._on_deanon_alt_picked()

                self.assertEqual(app.deanon_proposals[0]["proposed"], "Camille Durand")
                self.assertTrue(app.deanon_proposals[0]["apply"])
                self.assertEqual(
                    app.deanon_proposals[0]["status"], "Validé manuellement"
                )
                row_vals = tuple(app.deanon_tree.item("0", "values"))
                self.assertEqual(
                    row_vals[:3], ("✓ Oui", "Camille D.", "Camille Durand")
                )
            finally:
                release_shared_gui_app(app)
