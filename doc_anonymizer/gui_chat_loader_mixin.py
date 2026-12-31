# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement asynchrone et persistance des conversations (Étape 4)."""

import os
import tkinter as tk
from typing import Any, Dict, List, Optional
from doc_anonymizer.gui_async_tasks import GuiAsyncTaskOrchestrator
from doc_anonymizer.gui_loading_banner import set_loading_banner_state


class GuiChatLoaderMixin:
    """Chargement asynchrone et persistance des conversations."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _set_chats_loading_visual(
        self,
        active: bool,
        msg: str = "",
        cur: int = 0,
        tot: int = 0,
        worker_slots: Optional[Dict[int, str]] = None,
    ) -> None:
        """Affiche ou masque la barre de progression unifiée de l'étape 4."""
        if hasattr(self, "chats_loading_box"):
            prog = (cur, tot) if tot > 0 else None
            set_loading_banner_state(
                self.chats_loading_box,  # type: ignore[attr-defined]
                self.chats_loading_text_var,  # type: ignore[attr-defined]
                self.chats_loading_pbar,  # type: ignore[attr-defined]
                active=active,
                message=msg,
                progress=prog,
                worker_slots=worker_slots,
            )

    def _apply_loaded_chat_data(
        self, ini_path: str, chat_files: List[str], items: List[Dict[str, Any]]
    ) -> None:
        """Applique les conversations chargées dans l'interface."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self._set_chats_loading_visual(False)
        names_preview: str = ", ".join(os.path.basename(p) for p in chat_files[:5])
        summary_txt: str = (
            f"Sources détectées ({len(chat_files)}) : {names_preview}"
            if chat_files
            else "Sources de messageries et courriels détectées : aucune."
        )
        sum_var = self.chat_files_summary_var  # type: ignore[attr-defined]
        sum_var.set(summary_txt)
        self.chat_page_index: int = 0
        self.chat_filter_items = items
        self._render_chat_filter_tree(reset_scroll=True)  # type: ignore[attr-defined]

    def _refresh_chat_filter_list(self) -> None:
        """Charge les conversations en arrière-plan pour ne pas figer l'UI."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        msg_load: str = "Analyse des messageries et courriels en cours..."
        if hasattr(self, "chat_files_summary_var"):
            self.chat_files_summary_var.set(msg_load)  # type: ignore[attr-defined]
        banner = (
            {
                "box": self.chats_loading_box,  # type: ignore[attr-defined]
                "text_var": self.chats_loading_text_var,  # type: ignore[attr-defined]
                "pbar": self.chats_loading_pbar,  # type: ignore[attr-defined]
                "page_key": "chats",
            }
            if hasattr(self, "chats_loading_box")
            else None
        )

        def _worker() -> tuple[List[str], List[Dict[str, Any]]]:
            """Collecte les sources et conversations du dossier."""
            c_files = self.controller.list_chat_export_files(ini_path)
            c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            return c_files, c_items

        def _done(res: Any) -> None:
            """Applique les résultats sur le thread principal."""
            c_files, c_items = res if isinstance(res, tuple) else (list(), list())
            self._apply_loaded_chat_data(ini_path, c_files, c_items)

        GuiAsyncTaskOrchestrator.run_workspace_task(
            self,
            task_key="chats_load",
            ini_path=ini_path,
            loading_msg=msg_load,
            worker_fn=_worker,
            apply_fn=_done,
            banner_widgets=banner,
            track_email_progress=True,
        )

    def _persist_chat_filter_now(self) -> None:
        """Sauvegarde immédiatement la sélection des conversations."""
        ini_path: str = self.current_ini_var.get()
        if ini_path and hasattr(self, "chat_filter_items"):
            kept: int = self.controller.save_chat_conversation_filter_selection(
                ini_path, self.chat_filter_items
            )
            self.status_var.set(f"Conversations enregistrées : {kept} conservée(s).")
