# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement asynchrone et persistance des conversations (Étape 4)."""

import os
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Optional
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_loading_banner import (
    set_loading_banner_state,
    update_banner_worker_slots,
)
from doc_anonymizer.gui_table_utils import make_throttled_ui_progress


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
                before_widget=getattr(self, "chats_filter_bars_anchor", None),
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
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            c_files = self.controller.list_chat_export_files(ini_path)
            c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            self._apply_loaded_chat_data(ini_path, c_files, c_items)
            return
        if getattr(self, "_chats_loading_ini", "") == ini_path:
            return
        self._chats_loading_ini = ini_path
        msg_load: str = "Analyse des messageries et courriels en cours..."
        if hasattr(self, "chat_files_summary_var"):
            sum_var = self.chat_files_summary_var  # type: ignore[attr-defined]
            sum_var.set(msg_load)
        self._set_chats_loading_visual(True, msg_load, 0, 0, worker_slots={})
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            bg_fn("chats_load", msg_load)
        self._start_chat_bg_loader(ini_path)

    def _start_chat_bg_loader(self, ini_path: str) -> None:
        """Démarre le thread secondaire d'inspection des exports chats et mails."""
        on_prog = make_throttled_ui_progress(
            self, lambda m, c, t: self._set_chats_loading_visual(True, m, c, t)
        )

        def _on_slots(slots: Dict[int, str]) -> None:
            """Met à jour les emplacements fixes par thread actif sur l'UI."""
            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(
                        0,
                        lambda s=dict(slots): (
                            update_banner_worker_slots(
                                self.chats_loading_box,
                                s,  # type: ignore[attr-defined]
                            )
                            if hasattr(self, "chats_loading_box")
                            else None
                        ),
                    )  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        def _bg() -> None:
            """Inspecte les exports chats hors du thread principal."""
            EmailArchiveIndexCache.set_progress_callback(on_prog, _on_slots)
            try:
                c_files = self.controller.list_chat_export_files(ini_path)
                c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            except Exception:
                c_files, c_items = [], []
            finally:
                EmailArchiveIndexCache.set_progress_callback(None, None)

            def _ui() -> None:
                """Finalise le chargement sur le thread Tkinter."""
                self._chats_loading_ini = ""
                self._set_chats_loading_visual(False)
                bg_fn = getattr(self, "_set_background_task", None)
                if bg_fn is not None:
                    bg_fn("chats_load", "")
                self._apply_loaded_chat_data(ini_path, c_files, c_items)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()

    def _persist_chat_filter_now(self) -> None:
        """Sauvegarde immédiatement la sélection des conversations."""
        ini_path: str = self.current_ini_var.get()
        if ini_path and hasattr(self, "chat_filter_items"):
            kept: int = self.controller.save_chat_conversation_filter_selection(
                ini_path, self.chat_filter_items
            )
            self.status_var.set(f"Conversations enregistrées : {kept} conservée(s).")
