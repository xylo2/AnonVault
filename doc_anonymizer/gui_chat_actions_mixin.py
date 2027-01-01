# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions interactives et aperçu des messages sur les chats et mails (Étape 4)."""

import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List


class GuiChatActionsMixin:
    """Fournit l'aperçu des messages et les actions groupées sur les fils."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _set_chat_row_decision(self, idx: int, selected: bool) -> None:
        """Applique la décision garder/ignorer à une conversation."""
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        if 0 <= idx < len(items_list):
            items_list[idx]["selected"] = selected
            self._render_chat_filter_tree(  # type: ignore[attr-defined]
                reset_scroll=False
            )
            self._persist_chat_filter_now()  # type: ignore[attr-defined]

    def _open_chat_preview_dialog(self) -> None:
        """Ouvre la modale d'aperçu des premiers et derniers messages du fil."""
        from doc_anonymizer.chat_preview_service import ChatPreviewService
        from doc_anonymizer.gui_chat_preview_dialog import (
            ChatConversationPreviewDialog,
        )

        tree = getattr(self, "chat_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo(
                "Sélection requise", "Sélectionnez une conversation dans le tableau."
            )
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        item = items_list[idx]
        file_p: str = str(item.get("file_path") or item.get("path") or "")
        plat: str = str(item.get("platform") or "Messagerie")
        conv: str = str(item.get("conversation") or item.get("title") or "")
        subj_filter: str = conv if plat == "Email" else ""
        preview_data = ChatPreviewService.load_preview_messages(
            file_p, subject_filter=subj_filter
        )
        ChatConversationPreviewDialog(
            self,  # type: ignore[arg-type]
            platform=plat,
            conversation=conv,
            preview_data=preview_data,
            on_keep=lambda: self._set_chat_row_decision(idx, True),
            on_exclude=lambda: self._set_chat_row_decision(idx, False),
        )
