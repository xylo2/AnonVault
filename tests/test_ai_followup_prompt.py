# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'assistant de requête IA de suivi (Étape 9)."""

import os
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.ai_followup_prompt import AiFollowupPromptBuilder
from doc_anonymizer.gui_ai_followup_dialog import AiFollowupPromptDialog
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAiFollowupPrompt(unittest.TestCase):
    """Vérifie l'extraction des demandes IA, la génération de relance et la modale."""

    def test_extract_ai_requests_and_build_prompt(self) -> None:
        """Extrait les questions et pièces demandées puis assemble la relance."""
        raw_ai = (
            "Analyse préliminaire :\n"
            "- Pouvez-vous fournir le bulletin de salaire de mars 2025 ?\n"
            "- Il manque le justificatif d'arrêt de travail initial.\n"
        )
        reqs = AiFollowupPromptBuilder.extract_ai_requests(raw_ai)
        self.assertEqual(len(reqs), 2)
        prompt = AiFollowupPromptBuilder.build_followup_prompt(
            raw_ai,
            new_batch_files=["/tmp/batch_01/anonymized_part_002.txt"],
            extra_notes="Le certificat de Camille D. est désormais joint.",
        )
        self.assertIn("anonymized_part_002.txt", prompt)

    def test_list_recent_batch_files_and_dialog(self) -> None:
        """Liste les lots récents et vérifie l'anonymisation dans la modale."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            b1 = os.path.join(tmp_dir, "batch_01")
            os.makedirs(b1)
            f1 = os.path.join(b1, "anonymized_part_001.txt")
            with open(f1, "w", encoding="utf-8") as f_out:
                f_out.write("contenu")
            self.assertEqual(AiFollowupPromptBuilder.list_recent_batch_files(tmp_dir), [f1])
            root = acquire_shared_gui_app(tmp_dir)
            try:
                dlg = AiFollowupPromptDialog(
                    root,
                    raw_ai_text="Quelles pièces complémentaires pouvez-vous joindre ?",
                    recent_batches=[f1],
                    on_anonymize_notes=lambda s: s.replace("Utilisateur_A", "Utilisateur_U."),
                )
                dlg.txt_notes.insert("1.0", "Pièce transmise par Utilisateur_A.")
                dlg._regenerate_preview()
                self.assertIn("Utilisateur_U.", dlg.txt_preview.get("1.0", "end-1c"))
                with patch("tkinter.messagebox.showinfo"):
                    dlg._copy_prompt()
                self.assertIn("Utilisateur_U.", root.clipboard_get())
            finally:
                release_shared_gui_app(root)
