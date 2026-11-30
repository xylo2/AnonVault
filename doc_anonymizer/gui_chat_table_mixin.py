# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_chat_table_mixin.py."""
import os
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple


class GuiChatTableMixin:
    """Tableau filtrable, paginé et triable des conversations de messagerie."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _apply_loaded_chat_data(self, ini_path: str, chat_files: List[str], items: List[Dict[str, Any]]) -> None:
        """Applique les conversations chargées dans l'interface si le dossier est actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self.chat_files_summary_var.set(  # type: ignore[attr-defined]
            f"Exports de messageries détectés ({len(chat_files)}) : {', '.join(os.path.basename(p) for p in chat_files[:5])}"
            if chat_files else "Exports de messageries détectés : aucun."
        )
        self.chat_page_index: int = 0
        self.chat_filter_items = items
        self._render_chat_filter_tree()

    def _refresh_chat_filter_list(self) -> None:
        """Charge les conversations en arrière-plan pour ne pas figer l'UI."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        is_sync: bool = (getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            c_files = self.controller.list_chat_export_files(ini_path)
            c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            self._apply_loaded_chat_data(ini_path, c_files, c_items)
            return
        if getattr(self, "_chats_loading_ini", "") == ini_path:
            return
        self._chats_loading_ini = ini_path
        if hasattr(self, "chat_files_summary_var"):
            self.chat_files_summary_var.set("Analyse des messageries en cours...")  # type: ignore[attr-defined]
        if hasattr(self, "_set_background_task"):
            self._set_background_task("chats_load", "Analyse des messageries (WhatsApp, Teams, Telegram)...")  # type: ignore[attr-defined]

        def _bg() -> None:
            """Inspecte les exports chats hors du thread principal."""
            try:
                c_files = self.controller.list_chat_export_files(ini_path)
                c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            except Exception:
                c_files, c_items = [], []

            def _ui() -> None:
                """Finalise le chargement sur le thread Tkinter."""
                self._chats_loading_ini = ""
                if hasattr(self, "_set_background_task"):
                    self._set_background_task("chats_load", "")  # type: ignore[attr-defined]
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
            kept: int = self.controller.save_chat_conversation_filter_selection(ini_path, self.chat_filter_items)
            self.status_var.set(f"Conversations enregistrées : {kept} conversation(s) conservée(s).")

    def _get_chat_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné."""
        raw: str = self.chat_min_msg_var.get() if hasattr(self, "chat_min_msg_var") else ""  # type: ignore[attr-defined]
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_chat_view_changed(self) -> None:
        """Réinitialise la pagination lors d'un changement de filtre."""
        self.chat_page_index = 0
        self._render_chat_filter_tree()

    def _change_chat_page(self, delta: int) -> None:
        """Change la page courante du tableau des chats."""
        self.chat_page_index = max(0, getattr(self, "chat_page_index", 0) + delta)
        self._render_chat_filter_tree()

    def _on_chat_search_typed(self, _event: object = None) -> None:
        """Filtre la liste des chats lors de la saisie."""
        if hasattr(self, "ent_chat_search"):
            self.chat_filter_search_var.set(self.ent_chat_search.get())  # type: ignore[attr-defined]
        self.chat_page_index = 0
        self._render_chat_filter_tree()

    def _sort_chats_by_column(self, col_id: str) -> None:
        """Trie les conversations selon la colonne cliquée."""
        self.chat_sort_reverse = (not getattr(self, "chat_sort_reverse", True)) if getattr(self, "chat_sort_col", "count") == col_id else (col_id == "count")
        self.chat_sort_col = col_id
        self.chat_page_index = 0
        self._render_chat_filter_tree()

    @staticmethod
    def _format_chat_participants(item: Dict[str, Any]) -> str:
        """Formate proprement la liste des participants d'une conversation."""
        if item.get("participants_display"):
            return str(item["participants_display"])
        parts = item.get("participants", [])
        return ", ".join(str(p) for p in parts) if isinstance(parts, list) else str(parts or "")

    def _chat_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne de conversation."""
        plat_low, conv_low, part_low, cnt = str(item.get("platform") or "").lower(), str(item.get("conversation") or "").lower(), self._format_chat_participants(item).lower(), int(item.get("count", 0))
        sort_c: str = getattr(self, "chat_sort_col", "count")
        if sort_c == "keep": return (0 if item.get("selected") else 1, -cnt, conv_low)
        if sort_c == "platform": return (plat_low, conv_low, -cnt)
        if sort_c == "conversation": return (conv_low, part_low, -cnt)
        if sort_c == "participants": return (part_low, conv_low, -cnt)
        return (cnt, conv_low)

    def _render_chat_filter_tree(self) -> None:
        """Affiche la page courante des conversations dans le Treeview."""
        if not hasattr(self, "chat_filter_tree"): return
        for iid in self.chat_filter_tree.get_children(): self.chat_filter_tree.delete(iid)  # type: ignore[attr-defined]
        self.chat_filter_tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")  # type: ignore[attr-defined]
        self.chat_filter_tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")  # type: ignore[attr-defined]
        for col_id, base_lbl in {"keep": "STATUT", "platform": "MESSAGERIE", "conversation": "CONVERSATION", "participants": "PARTICIPANTS", "count": "MESSAGES"}.items():
            arrow: str = (" ▼" if getattr(self, "chat_sort_reverse", True) else " ▲") if getattr(self, "chat_sort_col", "count") == col_id else ""
            self.chat_filter_tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_chats_by_column(c))  # type: ignore[attr-defined]
        query: str = self.chat_filter_search_var.get().strip().lower() if hasattr(self, "chat_filter_search_var") else ""  # type: ignore[attr-defined]
        view_mode: str = self.chat_filter_view_var.get() if hasattr(self, "chat_filter_view_var") else "Tous"  # type: ignore[attr-defined]
        min_msgs: int = self._get_chat_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        kept_total, ignored_total = sum(1 for it in items_list if it.get("selected")), sum(1 for it in items_list if not it.get("selected"))
        indexed = sorted(enumerate(items_list), key=lambda pair: self._chat_sort_key(next(reversed(pair))), reverse=getattr(self, "chat_sort_reverse", True))
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            is_kept: bool = bool(item.get("selected"))
            if (view_mode == "Gardées" and not is_kept) or (view_mode == "Mises de côté" and is_kept) or int(item.get("count", 0)) < min_msgs: continue
            if self._matches_search_query(query, str(item.get("platform") or ""), str(item.get("conversation") or ""), self._format_chat_participants(item)): filtered.append((orig_idx, item))  # type: ignore[attr-defined]
        for orig_idx, item in self._paginate_and_update_controls(filtered, "chat_page_index", "chat_page_info_var", "btn_chat_prev_page", "btn_chat_next_page"):  # type: ignore[attr-defined]
            is_kept = bool(item.get("selected"))
            self.chat_filter_tree.insert("", "end", iid=str(orig_idx), values=("✓ Garder" if is_kept else "✕ Ignorer", str(item.get("platform") or ""), str(item.get("conversation") or ""), self._format_chat_participants(item), f"{item.get('count', 0)} msg"), tags=("kept" if is_kept else "ignored",))  # type: ignore[attr-defined]
        if hasattr(self, "chat_filter_summary_var"):
            self.chat_filter_summary_var.set(f"{kept_total} conversation(s) gardée(s) (vert) • {ignored_total} ignorée(s) (rouge) — Total : {len(items_list)}.")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_chat_view"):
            self.tabs_chat_view.set_option_labels({"Tous": f"Tous ({len(items_list)})", "Gardées": f"Gardées ({kept_total})", "Mises de côté": f"Mises de côté ({ignored_total})"})  # type: ignore[attr-defined]

    def _toggle_chat_row_by_id(self, row_id: str) -> None:
        """Inverse l'état sélectionné d'une ligne de conversation."""
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
            self._render_chat_filter_tree()
            self.chat_filter_tree.selection_remove(self.chat_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_chat_save_after_id", self._persist_chat_filter_now)  # type: ignore[attr-defined]

    def _toggle_selected_chat_filter(self, _event: object = None) -> None:
        """Inverse la conversation sélectionnée au clavier."""
        sel = self.chat_filter_tree.selection()  # type: ignore[attr-defined]
        if sel: self._toggle_chat_row_by_id(next(iter(sel)))

    def _set_all_chats_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Coche ou décoche en masse les conversations visibles."""
        query: str = self.chat_filter_search_var.get().strip().lower() if hasattr(self, "chat_filter_search_var") else ""  # type: ignore[attr-defined]
        min_msgs: int = self._get_chat_min_messages()
        for item in getattr(self, "chat_filter_items", []):
            if int(item.get("count", 0)) >= min_msgs and self._matches_search_query(query, str(item.get("platform") or ""), str(item.get("conversation") or ""), self._format_chat_participants(item)):  # type: ignore[attr-defined]
                item["selected"] = selected
            elif exclusive and selected:
                item["selected"] = False
        self._render_chat_filter_tree()
        self.chat_filter_tree.selection_remove(self.chat_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_chat_filter_now()

    def _save_chat_filter_and_continue(self) -> None:
        """Enregistre la sélection et passe à l'étape 5."""
        self._persist_chat_filter_now()
        self._show_page("mode")  # type: ignore[attr-defined]
