# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires pour l'aperçu rapide au double-clic / Entrée (Étapes 1 & 4)."""

import os
import re
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_source_preview_dialog import (
    SourceFilePreviewDialog,
    extract_source_preview_lines,
)
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


def _trigger_binding(widget: tk.Widget, sequence: str) -> None:
    """Invoque le gestionnaire lié à une séquence sans focus OS requis."""
    binding: str = widget.bind(sequence)
    if binding:
        script: str = binding.replace("%x", "180").replace("%y", "30")
        script = re.sub(r"%[a-zA-Z#?]", "0", script)
        try:
            widget.tk.call("eval", script)
        except tk.TclError as exc:
            if 'invoked "break" outside of a loop' not in str(exc):
                raise


class TestQuickPreviewStep1AndStep4(unittest.TestCase):
    """Vérifie l'aperçu 20 lignes à l'Étape 1 et l'aperçu chat à l'Étape 4."""

    def test_extract_source_preview_lines_caps_at_20(self) -> None:
        """Vérifie le plafonnement à 20 lignes et le repli fichier absent."""
        self.assertEqual(
            extract_source_preview_lines("/chemin/inexistant.txt"),
            ["Fichier introuvable ou inaccessible."],
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            sample_p: str = os.path.join(tmp_dir, "piece_test.txt")
            content: str = "\n".join(f"Ligne numéro {i}" for i in range(1, 35))
            with open(sample_p, "w", encoding="utf-8") as fh:
                fh.write(content)
            lines = extract_source_preview_lines(sample_p, max_lines=20)
            self.assertEqual(len(lines), 20)
            self.assertEqual(lines[0], "Ligne numéro 1")
            self.assertEqual(lines[-1], "Ligne numéro 20")

    def test_step1_and_step4_double_click_and_return_open_previews(self) -> None:
        """Vérifie que Double-1 et Return ouvrent les modales aux étapes 1 et 4."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            app = acquire_shared_gui_app(tmp_dir)
            try:
                sample_p: str = os.path.join(tmp_dir, "convocation.txt")
                with open(sample_p, "w", encoding="utf-8") as fh:
                    fh.write("Première ligne\nDeuxième ligne\n")
                app._show_page("documents")
                for iid in app.links_tree.get_children():
                    app.links_tree.delete(iid)
                app.links_tree.insert(
                    "",
                    "end",
                    iid="0",
                    values=("Fichier", "Local", "convocation.txt", sample_p),
                )
                app.links_tree.selection_set("0")
                app.links_tree.focus_set()
                app.update_idletasks()
                with patch.object(
                    SourceFilePreviewDialog, "__init__", return_value=None
                ) as mock_dlg:
                    _trigger_binding(app.links_tree, "<Double-1>")
                    _trigger_binding(app.links_tree, "<Return>")
                    self.assertEqual(mock_dlg.call_count, 2)

                app._show_page("chats")
                app.chat_filter_items = [
                    {
                        "platform": "WhatsApp",
                        "conversation": "Discussion Test",
                        "participants": ["Utilisateur_A", "Utilisateur_B"],
                        "count": 3,
                        "selected": True,
                        "file_path": sample_p,
                    }
                ]
                app._render_chat_filter_tree()
                app.chat_filter_tree.selection_set("0")
                app.chat_filter_tree.focus_set()
                app.update_idletasks()
                with patch.object(app, "_open_chat_preview_dialog") as mock_chat_prev:
                    _trigger_binding(app.chat_filter_tree, "<Double-1>")
                    _trigger_binding(app.chat_filter_tree, "<Return>")
                    self.assertEqual(mock_chat_prev.call_count, 2)
                _trigger_binding(app.chat_filter_tree, "<space>")
                self.assertFalse(app.chat_filter_items[0]["selected"])
            finally:
                release_shared_gui_app(app)
