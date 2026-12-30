# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'aperçu et de l'écran des messages chats (Étape 4)."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch
from desktop_app_kit.tree_pager import build_paginated_treeview
from doc_anonymizer.chat_preview_service import ChatPreviewService
from doc_anonymizer.gui_chat_filter_page import GuiChatFilterPageMixin
from doc_anonymizer.gui_chat_preview_dialog import ChatConversationPreviewDialog
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin


class _DummyChatsHost(GuiChatFilterPageMixin, GuiChatTableMixin, tk.Frame):
    """Hôte minimal héritant de tk.Frame pour tester l'Étape 4 complète."""

    def __init__(self, root: tk.Tk, items: list) -> None:
        """Initialise l'hôte factice et construit la page chats."""
        super().__init__(root)
        self.controller = MagicMock()
        self.controller.list_chat_export_files.return_value = []
        self.controller.load_chat_conversation_filter_items.return_value = items
        self.controller.save_chat_conversation_filter_selection.return_value = len(
            items
        )
        self.current_ini_var = tk.StringVar(value="config.ini")
        self.status_var = tk.StringVar(value="")
        self.chat_filter_items = items
        self.chat_sort_col = "count"
        self.chat_sort_reverse = True
        self.PAGE_SIZE = 50
        self.pages = {"chats": tk.Frame(self)}
        self._build_page_chats()

    @staticmethod
    def _build_tree_and_pager(
        parent_card: tk.Frame,
        columns: tuple,
        headers: tuple,
        on_toggle_row: object,
        on_space: object,
        on_prev: object,
        on_next: object,
        selectmode: str = "extended",
    ) -> tuple:
        """Délègue la création du Treeview paginé."""
        return build_paginated_treeview(
            parent_card,
            columns,
            headers,
            on_toggle_row,  # type: ignore[arg-type]
            on_space,
            on_prev,
            on_next,
            selectmode=selectmode,  # type: ignore[arg-type]
        )

    def _matches_search_query(self, query: str, *fields: str) -> bool:
        """Filtre textuel simple pour les tests."""
        return not query or all(
            tok in " ".join(fields).lower() for tok in query.split()
        )

    def _paginate_and_update_controls(self, filtered: list, *_args: object) -> list:
        """Retourne la tranche complète pour les tests."""
        return filtered

    def _scroll_tree_to_top(self, _tree: object) -> None:
        """No-op de défilement."""

    def _schedule_debounced_save(self, _attr: str, cb: object) -> None:
        """Exécute immédiatement la sauvegarde différée."""
        if callable(cb):
            cb()

    def _show_page(self, page_key: str) -> None:
        """Mémorise la page cible demandée."""
        self.last_page = page_key


class TestChatPreview(unittest.TestCase):
    """Vérifie l'extraction, l'aperçu et les actions sur les chats."""

    def test_service_extracts_first_and_last_messages(self) -> None:
        """Vérifie le découpage des premiers et derniers messages WhatsApp."""
        with tempfile.TemporaryDirectory() as tmpdir:
            chat_p = os.path.join(tmpdir, "WhatsApp_Discussion.txt")
            lines = [
                f"[12/03/2026 10:0{i}] Utilisateur_A : Message numéro {i}"
                for i in range(8)
            ]
            lines.append("Ligne de continuation du dernier message")
            with open(chat_p, "w", encoding="utf-8") as f_out:
                f_out.write("\n".join(lines) + "\n")
            data = ChatPreviewService.load_preview_messages(chat_p, sample_size=3)
            self.assertEqual(data["total"], 8)
            self.assertEqual(len(data["first"]), 3)
            self.assertEqual(len(data["last"]), 3)
            self.assertIn("Message numéro 0", data["first"][0]["body"])
            self.assertIn("continuation", data["last"][-1]["body"])

    def test_service_handles_missing_and_unstructured_text(self) -> None:
        """Vérifie les replis sur fichier absent ou lignes sans horodatage."""
        self.assertEqual(
            ChatPreviewService.load_preview_messages("/chemin/inexistant.json"),
            {"total": 0, "first": [], "last": []},
        )
        parsed = ChatPreviewService._parse_messages_from_text("Simple note isolée")
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["sender"], "Message")

    def test_dialog_and_table_actions(self) -> None:
        """Vérifie l'ouverture de la modale, le tri et les sélections de chats."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                chat_p = os.path.join(tmpdir, "chat.txt")
                with open(chat_p, "w", encoding="utf-8") as f_out:
                    f_out.write("[01/04/2026 09:00] Contact_A : Bonjour\n")
                items = [
                    {
                        "file_path": chat_p,
                        "platform": "WhatsApp",
                        "conversation": "Discussion Test",
                        "participants": ["Contact_A"],
                        "count": 12,
                        "selected": False,
                    },
                    {
                        "file_path": chat_p,
                        "platform": "Signal",
                        "conversation": "Groupe Famille",
                        "participants": ["Contact_B"],
                        "count": 3,
                        "selected": True,
                    },
                ]
                host = _DummyChatsHost(root, items)
                host._refresh_chat_filter_list()
                host.chat_min_msg_var.set("≥ 5 msgs")
                host._on_chat_view_changed()
                host.chat_min_msg_var.set("Tous msgs")
                host._change_chat_page(1)
                host.ent_chat_search.insert(0, "Discussion")
                host._on_chat_search_typed()
                host.ent_chat_search.delete(0, "end")
                host._on_chat_search_typed()
                for col in (
                    "keep",
                    "platform",
                    "conversation",
                    "participants",
                    "count",
                ):
                    host._sort_chats_by_column(col)

                with patch(
                    "doc_anonymizer.gui_chat_actions_mixin.messagebox.showinfo"
                ) as m_info:
                    host._open_chat_preview_dialog()
                    m_info.assert_called_once()

                host.chat_filter_tree.selection_set(("0",))
                with patch.object(ChatConversationPreviewDialog, "grab_set"):
                    with patch.object(ChatConversationPreviewDialog, "destroy"):
                        host._open_chat_preview_dialog()

                with patch.object(ChatConversationPreviewDialog, "grab_set"):
                    dlg_empty = ChatConversationPreviewDialog(
                        root,
                        platform="Signal",
                        conversation="Vide",
                        preview_data={"total": 0, "first": [], "last": []},
                        on_keep=lambda: host._set_chat_row_decision(0, True),
                        on_exclude=lambda: host._set_chat_row_decision(0, False),
                    )
                    dlg_empty._handle_keep()
                    self.assertTrue(items[0]["selected"])

                    dlg_exc = ChatConversationPreviewDialog(
                        root,
                        platform="Signal",
                        conversation="Test",
                        preview_data=ChatPreviewService.load_preview_messages(chat_p),
                        on_keep=lambda: host._set_chat_row_decision(0, True),
                        on_exclude=lambda: host._set_chat_row_decision(0, False),
                    )
                    dlg_exc._handle_exclude()
                    self.assertFalse(items[0]["selected"])

                host._toggle_chat_row_by_id("0")
                self.assertTrue(items[0]["selected"])
                host.chat_filter_tree.selection_set(("0",))
                host._toggle_selected_chat_filter()
                self.assertFalse(items[0]["selected"])
                host._set_all_chats_selected(True, exclusive=True)
                self.assertTrue(items[0]["selected"])
                host._save_chat_filter_and_continue()
                self.assertEqual(host.last_page, "mode")
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
