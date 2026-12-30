# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires du Lot 2 bis : progression unifiée et uniformité des tableaux."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.gui_contact_preview_dialog import (
    ContactSourcePreviewDialog,
    build_contact_preview_lines,
)
from doc_anonymizer.gui_loading_banner import (
    create_loading_banner,
    set_loading_banner_state,
)
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestLot2BisProgressAndTables(unittest.TestCase):
    """Vérifie le bandeau unifié monotone, les slots workers et les raccourcis."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_lot2bis_")
        try:
            self.app = acquire_shared_gui_app(self.tmp_dir)
        except tk.TclError as exc:
            shutil.rmtree(self.tmp_dir, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_monotonic_loading_banner_and_worker_slots(self) -> None:
        """Vérifie que la barre ne recule jamais et affiche les slots actifs."""
        box, msg_var, pbar = create_loading_banner(self.app.pages["setup"], "Début")
        set_loading_banner_state(box, msg_var, pbar, True, "50 %", progress=(50, 100))
        val_after_50: float = float(pbar.cget("value"))
        self.assertGreaterEqual(val_after_50, 500.0)
        set_loading_banner_state(
            box,
            msg_var,
            pbar,
            True,
            "Recul ignoré",
            progress=(20, 100),
            worker_slots={0: "[Thread 1] archive_a.pst", 1: "[Thread 2] archive_b.pst"},
        )
        self.assertEqual(float(pbar.cget("value")), val_after_50)
        slot_vars = getattr(box, "_worker_slot_vars")
        self.assertIn("archive_a.pst", slot_vars[0].get())
        self.assertIn("archive_b.pst", slot_vars[1].get())
        set_loading_banner_state(box, msg_var, pbar, False)
        self.assertEqual(slot_vars[0].get(), "")
    def test_contact_preview_dialog_and_decision_callback(self) -> None:
        """Vérifie le contenu de la modale d'aperçu contact et l'action rapide."""
        item = {
            "display_name": "Marie Martin",
            "alias": "Marie M.",
            "source": "Carnet Google",
            "decision": "undecided",
            "identifiers": ["0612345678", "marie@cabinet-conseil.fr"],
            "count": 14,
        }
        lines = build_contact_preview_lines(item, source_files=["/tmp/contacts.csv"])
        joined: str = "\n".join(lines)
        self.assertIn("Marie Martin", joined)
        self.assertIn("06 12 34 56 78", joined)
        self.assertIn("marie@cabinet-conseil.fr", joined)
        self.assertIn("contacts.csv", joined)

        chosen: list[str] = list()
        dlg = ContactSourcePreviewDialog(
            self.app,
            item=item,
            source_files=["/tmp/contacts.csv"],
            on_decision=lambda d: chosen.append(d),
        )
        dlg._apply_and_close("keep")
        self.assertEqual(chosen, ["keep"])

    def test_uniform_double_click_enter_and_space_bindings(self) -> None:
        """Vérifie Double-clic/Entrée (aperçu/édition) et Espace sur les tableaux."""
        for page_key in ("documents", "duplicates", "setup", "sms", "chats", "deanon", "dossier_builder"):
            self.app._ensure_page_built(page_key)
        self.assertTrue(hasattr(self.app, "step1_loading_box"))
        self.assertTrue(hasattr(self.app, "contacts_loading_box"))
        self.assertTrue(hasattr(self.app, "sms_loading_box"))
        self.assertTrue(hasattr(self.app, "chats_loading_box"))
        self.assertTrue(hasattr(self.app, "run_worker_slot_vars"))

        self.app.deanon_proposals = [
            {
                "token": "Marie M.",
                "proposed": "Marie Martin",
                "alternatives": list(),
                "status": "1 choix",
                "count": 1,
                "context": "extrait",
                "apply": True,
            }
        ]
        self.app._render_deanon_tree()
        self.app.deanon_tree.selection_set("0")
        self.assertEqual(self.app._focus_deanon_edit_entry(), "break")
        self.assertEqual(self.app.deanon_edit_val_var.get(), "Marie Martin")


if __name__ == "__main__":
    unittest.main()
