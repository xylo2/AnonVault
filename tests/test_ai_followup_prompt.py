# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'assistant de requête IA de suivi (Étape 9)."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.ai_followup_prompt import AiFollowupPromptBuilder
from doc_anonymizer.gui_ai_followup_dialog import AiFollowupPromptDialog


class TestAiFollowupPrompt(unittest.TestCase):
    """Vérifie l'extraction des demandes IA, la génération de relance et la modale."""

    def test_extract_ai_requests_and_build_prompt(self) -> None:
        """Extrait les questions et pièces demandées puis assemble la relance."""
        raw_ai = (
            "Analyse préliminaire :\n"
            "- Pouvez-vous fournir le bulletin de salaire de mars 2025 ?\n"
            "- Il manque le justificatif d'arrêt de travail initial.\n"
            "- Phrase neutre sans demande particulière.\n"
            "- Pouvez-vous fournir le bulletin de salaire de mars 2025 ?\n"
        )
        reqs = AiFollowupPromptBuilder.extract_ai_requests(raw_ai)
        self.assertEqual(len(reqs), 2)
        self.assertIn("bulletin de salaire", reqs[0])

        prompt = AiFollowupPromptBuilder.build_followup_prompt(
            raw_ai,
            new_batch_files=["/tmp/batch_01/anonymized_part_002.txt"],
            extra_notes="Le certificat de Camille D. est désormais joint.",
        )
        self.assertIn("anonymized_part_002.txt", prompt)
        self.assertIn("Camille D.", prompt)
        self.assertIn("alias anonymisés", prompt)

    def test_list_recent_batch_files(self) -> None:
        """Liste les fichiers de lots anonymisés récents dans results_dir."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            b1 = os.path.join(tmp_dir, "batch_01")
            os.makedirs(b1)
            f1 = os.path.join(b1, "anonymized_part_001.txt")
            with open(f1, "w", encoding="utf-8") as f_out:
                f_out.write("contenu")
            found = AiFollowupPromptBuilder.list_recent_batch_files(tmp_dir)
            self.assertEqual(found, [f1])
            self.assertEqual(AiFollowupPromptBuilder.list_recent_batch_files(""), [])
    def test_followup_dialog_anonymizes_notes_and_copies(self) -> None:
        """Vérifie l'anonymisation des notes et la copie presse-papiers dans la modale."""
        root = tk.Tk()
        root.withdraw()
        try:
            dlg = AiFollowupPromptDialog(
                root,
                raw_ai_text="Quelles pièces complémentaires pouvez-vous joindre ?",
                recent_batches=["/tmp/batch_01/anonymized_part_001.txt"],
                on_anonymize_notes=lambda s: s.replace("Utilisateur_A", "Utilisateur_U."),
            )
            dlg.txt_notes.insert("1.0", "Pièce transmise par Utilisateur_A.")
            dlg._regenerate_preview()
            preview: str = dlg.txt_preview.get("1.0", "end-1c")
            self.assertIn("Utilisateur_U.", preview)
            self.assertNotIn("Utilisateur_A", preview)
            with patch("tkinter.messagebox.showinfo"):
                dlg._copy_prompt()
            self.assertIn("Utilisateur_U.", root.clipboard_get())
            dlg.destroy()
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
