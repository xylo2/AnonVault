# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la synchronisation des occurrences d'audit (Étape 7)."""

import os
import tempfile
import unittest
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.gui_controller import AnonymizerGuiController
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAuditOccurrencesSync(unittest.TestCase):
    """Vérifie le comptage réel, les variantes accentuées/inversées et l'aperçu."""

    def test_accent_and_reversed_order_occurrences_and_obsolete_flag(self) -> None:
        """Retrouve les occurrences avec accents ou ordre inversé et marque 0x obsolète."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            ctrl = AnonymizerGuiController(tmp_dir)
            ini_path = ctrl.create_workspace("Affaire_Audit_Sync")
            paths = ctrl.resolve_workspace_paths(ini_path)

            tr_file = os.path.join(
                paths["transcriptions_dir"], "2026-01", "PDF", "note.txt"
            )
            os.makedirs(os.path.dirname(tr_file), exist_ok=True)
            with open(tr_file, "w", encoding="utf-8") as f_tr:
                f_tr.write(
                    "Ligne 1 : entretien avec Valmont Élodie ce matin.\n"
                    "Ligne 2 : signature de Elodie Valmont au bas de l'acte.\n"
                )

            with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_aud:
                f_aud.write("Elodie Valmont = \nAncien Fantome = Ancien F.\n")

            self.assertEqual(
                AuditReviewService.count_candidate_occurrences(paths, "Elodie Valmont"),
                2,
            )
            self.assertEqual(
                AuditReviewService.count_candidate_occurrences(paths, "Ancien Fantome"),
                0,
            )
            occs = AuditReviewService.load_audit_occurrences(
                paths, "Elodie Valmont", alias="Elodie V."
            )
            self.assertEqual(len(occs), 2)
            self.assertEqual(occs[0]["matched_term"], "Valmont Élodie")
            self.assertIn("Elodie V.", occs[0]["anon_excerpt"])
            app = acquire_shared_gui_app(tmp_dir)
            try:
                app.controller = ctrl
                app.current_ini_var.set(ini_path)
                app._refresh_audit_list()
                rows = [
                    tuple(app.audit_tree.item(iid, "values"))
                    for iid in app.audit_tree.get_children()
                ]
                self.assertEqual(
                    rows[0], ("2x", "À vérifier", "Elodie Valmont", "Elodie V.")
                )
                self.assertEqual(
                    rows[1],
                    ("0x (obsolète)", "À vérifier", "Ancien Fantome", "Ancien F."),
                )
                self.assertEqual(app.audit_alias_edit_var.get(), "Elodie V.")

                first_iid = next(iter(app.audit_tree.get_children()))
                app.audit_tree.selection_set(first_iid)
                app._exclude_selected_audit()
                rem_rows = [
                    tuple(app.audit_tree.item(iid, "values"))
                    for iid in app.audit_tree.get_children()
                ]
                self.assertEqual(
                    rem_rows,
                    [("0x (obsolète)", "À vérifier", "Ancien Fantome", "Ancien F.")],
                )
                with open(paths["excluded_words_file"], "r", encoding="utf-8") as f_ex:
                    ex_txt = f_ex.read()
                self.assertIn("elodie", ex_txt)
                self.assertIn("valmont", ex_txt)
            finally:
                release_shared_gui_app(app)


if __name__ == "__main__":
    unittest.main()
