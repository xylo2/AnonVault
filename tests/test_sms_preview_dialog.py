# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour la modale d'aperçu des messages SMS."""

import tkinter as tk
import unittest
from doc_anonymizer.gui_sms_preview_dialog import SmsConversationPreviewDialog


class TestSmsConversationPreviewDialog(unittest.TestCase):
    """Vérifie le défilement, le retour à la ligne et les actions de la modale SMS."""

    def setUp(self) -> None:
        """Initialise une fenêtre racine Tkinter masquée."""
        self.root = tk.Tk()
        self.root.withdraw()

    def tearDown(self) -> None:
        """Détruit proprement la fenêtre racine."""
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    def test_scrollbar_and_dynamic_header_wraplength(self) -> None:
        """Vérifie la présence de scroll_preview et le wraplength dynamique."""
        long_msgs = [
            {"date": f"0{i}/01/2026 10:00", "direction": "Reçu", "body": "Texte long " * 30}
            for i in range(1, 6)
        ]
        actions_called = []
        dlg = SmsConversationPreviewDialog(
            self.root,
            phone="06 00 00 00 01",
            display_name="Utilisateur_A_Nom_Tres_Long_Pour_Test_Affichage",
            preview_data={"total": 12, "first": long_msgs, "last": long_msgs},
            on_keep=lambda: actions_called.append("keep"),
            on_exclude=lambda: actions_called.append("exclude"),
        )
        dlg.update_idletasks()
        self.assertTrue(hasattr(dlg, "scroll_preview"))
        self.assertTrue(dlg.txt_preview.cget("yscrollcommand"))
        self.assertGreater(int(dlg.lbl_header_title.cget("wraplength")), 300)
        dlg._handle_keep()
        self.assertEqual(actions_called, ["keep"])


if __name__ == "__main__":
    unittest.main()
