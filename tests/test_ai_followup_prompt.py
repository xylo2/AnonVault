# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de la modale de requête IA de suivi (Étape 9)."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_ai_followup_dialog import AiFollowupPromptDialog
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAiFollowupPrompt(unittest.TestCase):
    """Vérifie l'anonymisation en direct des notes et la copie dans la modale."""

    def test_dialog_anonymizes_notes_and_copies_followup_prompt(self) -> None:
        """Anonymise les notes saisies et copie la requête complète."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            batch_dir = os.path.join(tmp_dir, "batch_01")
            os.makedirs(batch_dir)
            batch_file = os.path.join(batch_dir, "anonymized_part_001.txt")
            with open(batch_file, "w", encoding="utf-8") as f_out:
                f_out.write("contenu")
            root = acquire_shared_gui_app(tmp_dir)
            try:
                dlg = AiFollowupPromptDialog(
                    root,
                    raw_ai_text="Quelles pièces complémentaires pouvez-vous joindre ?",
                    recent_batches=[batch_file],
                    on_anonymize_notes=lambda s: s.replace(
                        "Utilisateur_A", "Utilisateur_U."
                    ),
                )
                dlg.txt_notes.insert("1.0", "Pièce transmise par Utilisateur_A.")
                dlg._regenerate_preview()
                preview = dlg.txt_preview.get("1.0", "end-1c")
                self.assertIn("anonymized_part_001.txt", preview)
                self.assertIn("Utilisateur_U.", preview)
                self.assertNotIn("Utilisateur_A", preview)
                with patch("tkinter.messagebox.showinfo"):
                    dlg._copy_prompt()
                self.assertEqual(root.clipboard_get().strip(), preview.strip())
            finally:
                release_shared_gui_app(root)
