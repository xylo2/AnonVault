# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tableau filtrable, paginé et triable des conversations (Étape 4)."""

import os
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_chat_actions_mixin import GuiChatActionsMixin
from doc_anonymizer.gui_comm_tree_helpers import (
    chat_sort_key,
    configure_comm_tree_headers,
    format_chat_participants,
)
from doc_anonymizer.gui_loading_banner import set_loading_banner_state


class GuiChatTableMixin(GuiChatActionsMixin):
    """Tableau filtrable, paginé et triable des conversations et fils mails."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _set_chats_loading_visual(
        self, active: bool, msg: str = "", cur: int = 0, tot: int = 0
    ) -> None:
        """Affiche ou masque la barre de progression animée de l'étape 4."""
        if hasattr(self, "chats_loading_box"):
            prog = (cur, tot) if tot > 0 else None
            set_loading_banner_state(
                self.chats_loading_box,  # type: ignore[attr-defined]
                self.chats_loading_text_var,  # type: ignore[attr-defined]
                self.chats_loading_pbar,  # type: ignore[attr-defined]
                active=active,
                message=msg,
                progress=prog,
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
        self._render_chat_filter_tree(reset_scroll=True)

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
        self._set_chats_loading_visual(True, msg_load)
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            bg_fn("chats_load", msg_load)
        self._start_chat_bg_loader(ini_path)

    def _start_chat_bg_loader(self, ini_path: str) -> None:
        """Démarre le thread secondaire d'inspection des exports chats et mails."""

        def _on_progress(msg: str, cur: int = 0, tot: int = 0) -> None:
            """Relaye l'avancement en direct sur le thread Tkinter."""
            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(
                        0,
                        lambda m=msg, c=cur, t=tot: self._set_chats_loading_visual(
                            True, m, c, t
                        ),
                    )  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        def _bg() -> None:
            """Inspecte les exports chats hors du thread principal."""
            EmailArchiveIndexCache.set_progress_callback(_on_progress)
            try:
                c_files = self.controller.list_chat_export_files(ini_path)
                c_items = self.controller.load_chat_conversation_filter_items(ini_path)
            except Exception:
                c_files, c_items = [], []
            finally:
                EmailArchiveIndexCache.set_progress_callback(None)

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

    def _get_chat_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné."""
        raw: str = (
            self.chat_min_msg_var.get()  # type: ignore[attr-defined]
            if hasattr(self, "chat_min_msg_var")
            else ""
        )
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_chat_view_changed(self) -> None:
        """Réinitialise la pagination, le scroll et rafraîchit la vue."""
        self.chat_page_index = 0
        self._render_chat_filter_tree(reset_scroll=True)

    def _change_chat_page(self, delta: int) -> None:
        """Change la page courante du tableau des chats et remonte en haut."""
        self.chat_page_index = max(0, getattr(self, "chat_page_index", 0) + delta)
        self._render_chat_filter_tree(reset_scroll=True)

    def _on_chat_search_typed(self, _event: object = None) -> None:
        """Filtre la liste des chats lors de la saisie et remonte en haut."""
        if hasattr(self, "ent_chat_search"):
            s_var = self.chat_filter_search_var  # type: ignore[attr-defined]
            s_var.set(self.ent_chat_search.get())  # type: ignore[attr-defined]
        self.chat_page_index = 0
        self._render_chat_filter_tree(reset_scroll=True)

    def _sort_chats_by_column(self, col_id: str) -> None:
        """Trie les conversations selon la colonne cliquée."""
        cur_c: str = getattr(self, "chat_sort_col", "count")
        cur_r: bool = getattr(self, "chat_sort_reverse", True)
        self.chat_sort_reverse = (not cur_r) if cur_c == col_id else (col_id == "count")
        self.chat_sort_col = col_id
        self.chat_page_index = 0
        self._render_chat_filter_tree(reset_scroll=True)

    def _chat_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne de conversation."""
        return chat_sort_key(item, getattr(self, "chat_sort_col", "count"))

    def _filter_and_sort_chats(
        self, items_list: List[Dict[str, Any]], cur_r: bool
    ) -> List[Tuple[int, Dict[str, Any]]]:
        """Applique le tri, le filtre de statut, le volume et la recherche texte."""
        s_var = getattr(self, "chat_filter_search_var", None)
        query: str = s_var.get().strip().lower() if s_var is not None else ""
        v_var = getattr(self, "chat_filter_view_var", None)
        view_mode: str = v_var.get() if v_var is not None else "Tous"
        min_msgs: int = self._get_chat_min_messages()
        indexed = sorted(
            enumerate(items_list),
            key=lambda p: self._chat_sort_key(next(reversed(p))),
            reverse=cur_r,
        )
        return [
            (idx, it)
            for idx, it in indexed
            if not (
                (view_mode == "Gardées" and not it.get("selected"))
                or (view_mode == "Mises de côté" and it.get("selected"))
                or int(it.get("count", 0)) < min_msgs
            )
            and self._matches_search_query(
                query,
                str(it.get("platform") or ""),
                str(it.get("conversation") or ""),
                format_chat_participants(it),
            )  # type: ignore[attr-defined]
        ]

    def _update_chat_summary_widgets(
        self, total_cnt: int, kept_cnt: int, ignored_cnt: int
    ) -> None:
        """Met à jour le résumé et les compteurs d'onglets des conversations."""
        if hasattr(self, "chat_filter_summary_var"):
            sum_var = self.chat_filter_summary_var  # type: ignore[attr-defined]
            sum_var.set(
                f"{kept_cnt} conversation(s) gardée(s) (vert) • {ignored_cnt}"
                f" ignorée(s) (rouge) — Total : {total_cnt}."
            )
        tabs = getattr(self, "tabs_chat_view", None)
        if tabs is not None:
            tabs.set_option_labels(
                {
                    "Tous": f"Tous ({total_cnt})",
                    "Gardées": f"Gardées ({kept_cnt})",
                    "Mises de côté": f"Mises de côté ({ignored_cnt})",
                }
            )

    def _render_chat_filter_tree(self, reset_scroll: bool = False) -> None:
        """Affiche la page courante des conversations dans le Treeview."""
        if not hasattr(self, "chat_filter_tree"):
            return
        tree = self.chat_filter_tree  # type: ignore[attr-defined]
        cols_lbl = {
            "keep": "STATUT",
            "platform": "PLATEFORME",
            "conversation": "CONVERSATION / SUJET",
            "participants": "PARTICIPANTS",
            "count": "MESSAGES",
        }
        cur_c: str = getattr(self, "chat_sort_col", "count")
        cur_r: bool = getattr(self, "chat_sort_reverse", True)
        configure_comm_tree_headers(
            tree, cols_lbl, cur_c, cur_r, self._sort_chats_by_column
        )
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        kept_total: int = sum(1 for it in items_list if it.get("selected"))
        filtered = self._filter_and_sort_chats(items_list, cur_r)
        for orig_idx, item in self._paginate_and_update_controls(
            filtered,
            "chat_page_index",
            "chat_page_info_var",
            "btn_chat_prev_page",
            "btn_chat_next_page",
        ):  # type: ignore[attr-defined]
            is_kept: bool = bool(item.get("selected"))
            tree.insert(
                "",
                "end",
                iid=str(orig_idx),
                values=(
                    "✓ Garder" if is_kept else "✕ Ignorer",
                    str(item.get("platform") or ""),
                    str(item.get("conversation") or ""),
                    format_chat_participants(item),
                    f"{item.get('count', 0)} msg",
                ),
                tags=("kept" if is_kept else "ignored",),
            )
        if reset_scroll:
            self._scroll_tree_to_top(tree)  # type: ignore[attr-defined]
        self._update_chat_summary_widgets(
            len(items_list), kept_total, len(items_list) - kept_total
        )

    def _toggle_chat_row_by_id(self, row_id: str) -> None:
        """Inverse l'état sélectionné d'une ligne de conversation."""
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
            self._render_chat_filter_tree()
            tree = self.chat_filter_tree  # type: ignore[attr-defined]
            tree.selection_remove(tree.selection())
            self._schedule_debounced_save(
                "_chat_save_after_id", self._persist_chat_filter_now
            )  # type: ignore[attr-defined]

    def _toggle_selected_chat_filter(self, _event: object = None) -> None:
        """Inverse en lot toutes les conversations sélectionnées au clavier."""
        tree = self.chat_filter_tree  # type: ignore[attr-defined]
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        changed: bool = False
        for iid in tree.selection():
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                items_list[int(iid)]["selected"] = not bool(
                    items_list[int(iid)].get("selected")
                )
                changed = True
        if changed:
            self._render_chat_filter_tree()
            tree.selection_remove(tree.selection())
            self._schedule_debounced_save(
                "_chat_save_after_id", self._persist_chat_filter_now
            )  # type: ignore[attr-defined]

    def _set_all_chats_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Coche ou décoche les conversations sélectionnées (ou visibles)."""
        items_list: List[Dict[str, Any]] = getattr(self, "chat_filter_items", [])
        tree = getattr(self, "chat_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if sel and not exclusive:
            for iid in sel:
                if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                    items_list[int(iid)]["selected"] = selected
        else:
            s_var = getattr(self, "chat_filter_search_var", None)
            query: str = s_var.get().strip().lower() if s_var is not None else ""
            min_msgs: int = self._get_chat_min_messages()
            for item in items_list:
                if int(item.get("count", 0)) >= min_msgs and self._matches_search_query(
                    query,
                    str(item.get("platform") or ""),
                    str(item.get("conversation") or ""),
                    format_chat_participants(item),
                ):  # type: ignore[attr-defined]
                    item["selected"] = selected
                elif exclusive and selected:
                    item["selected"] = False
        self._render_chat_filter_tree()
        if tree is not None:
            tree.selection_remove(tree.selection())
        self._persist_chat_filter_now()

    def _save_chat_filter_and_continue(self) -> None:
        """Enregistre la sélection et passe à l'étape 5."""
        self._persist_chat_filter_now()
        self._show_page("mode")  # type: ignore[attr-defined]
