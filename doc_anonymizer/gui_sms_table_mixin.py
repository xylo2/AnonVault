# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tableau filtrable, paginé et triable des numéros SMS (Étape 3)."""

import os
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple
from doc_anonymizer.gui_comm_tree_helpers import (
    configure_comm_tree_headers,
    get_tree_yview_top,
    restore_tree_scroll,
    sms_sort_key,
)
from doc_anonymizer.gui_sms_actions_mixin import GuiSmsActionsMixin


class GuiSmsTableMixin(GuiSmsActionsMixin):
    """Tableau filtrable, paginé et triable des numéros et contacts SMS."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _apply_loaded_sms_data(
        self, ini_path: str, xml_list: List[str], items: List[Dict[str, Any]]
    ) -> None:
        """Applique les numéros SMS chargés dans l'interface."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        names_preview: str = ", ".join(os.path.basename(p) for p in xml_list[:5])
        summary_txt: str = (
            f"Exports SMS (.xml) détectés ({len(xml_list)}) : {names_preview}"
            if xml_list
            else "Exports SMS (.xml) détectés : aucun."
        )
        sum_var = self.sms_files_summary_var  # type: ignore[attr-defined]
        sum_var.set(summary_txt)
        self.sms_page_index: int = 0
        self.sms_filter_items = items
        self._render_sms_filter_tree(reset_scroll=True)

    def _start_sms_bg_loader(self, ini_path: str) -> None:
        """Charge les numéros SMS dans un thread secondaire."""

        def _bg() -> None:
            """Inspecte les exports SMS hors du thread principal."""
            try:
                s_files = self.controller.list_sms_export_files(ini_path)
                s_items = self.controller.load_sms_number_filter_items(ini_path)
            except Exception:
                s_files, s_items = [], []

            def _ui() -> None:
                """Finalise le chargement SMS sur le thread Tkinter."""
                self._sms_loading_ini = ""
                bg_ui = getattr(self, "_set_background_task", None)
                if bg_ui is not None:
                    bg_ui("sms_load", "")
                self._apply_loaded_sms_data(ini_path, s_files, s_items)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()

    def _refresh_sms_number_list(self) -> None:
        """Charge les numéros SMS en arrière-plan ou en mode synchrone."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_loaded_sms_data(
                ini_path,
                self.controller.list_sms_export_files(ini_path),
                self.controller.load_sms_number_filter_items(ini_path),
            )
            return
        if getattr(self, "_sms_loading_ini", "") == ini_path:
            return
        self._sms_loading_ini = ini_path
        if hasattr(self, "sms_files_summary_var"):
            sum_var = self.sms_files_summary_var  # type: ignore[attr-defined]
            sum_var.set("Analyse des exports SMS en cours...")
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            bg_fn("sms_load", "Analyse des exports SMS...")
        self._start_sms_bg_loader(ini_path)

    def _persist_sms_filter_now(self) -> None:
        """Sauvegarde immédiatement la sélection des numéros SMS."""
        ini_path: str = self.current_ini_var.get()
        if ini_path and getattr(self, "sms_filter_items", None):
            kept: int = self.controller.save_sms_number_filter_selection(
                ini_path, self.sms_filter_items
            )
            self.status_var.set(f"Numéros SMS enregistrés : {kept} conservé(s).")

    def _get_sms_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné pour les SMS."""
        raw: str = (
            self.sms_min_msg_var.get()  # type: ignore[attr-defined]
            if hasattr(self, "sms_min_msg_var")
            else ""
        )
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_sms_view_changed(self) -> None:
        """Réinitialise la pagination, le scroll et rafraîchit la vue SMS."""
        self.sms_page_index = 0
        self._render_sms_filter_tree(reset_scroll=True)

    def _change_sms_page(self, delta: int) -> None:
        """Change la page courante du tableau des SMS et remonte en haut."""
        self.sms_page_index = max(0, getattr(self, "sms_page_index", 0) + delta)
        self._render_sms_filter_tree(reset_scroll=True)

    def _on_sms_search_typed(self, _event: object = None) -> None:
        """Filtre la liste des numéros SMS lors de la saisie et remonte en haut."""
        if hasattr(self, "ent_sms_search"):
            s_var = self.sms_filter_search_var  # type: ignore[attr-defined]
            s_var.set(self.ent_sms_search.get())  # type: ignore[attr-defined]
        self.sms_page_index = 0
        self._render_sms_filter_tree(reset_scroll=True)

    def _sort_sms_by_column(self, col_id: str) -> None:
        """Trie les numéros SMS selon la colonne cliquée."""
        cur_col: str = getattr(self, "sms_sort_col", "count")
        cur_rev: bool = getattr(self, "sms_sort_reverse", True)
        self.sms_sort_reverse = (
            (not cur_rev) if cur_col == col_id else (col_id == "count")
        )
        self.sms_sort_col = col_id
        self.sms_page_index = 0
        self._render_sms_filter_tree(reset_scroll=True)

    def _sms_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne SMS."""
        return sms_sort_key(item, getattr(self, "sms_sort_col", "count"))

    @staticmethod
    def _is_short_sms_item(item: Dict[str, Any]) -> bool:
        """Indique si un élément SMS correspond à un numéro court."""
        from doc_anonymizer.sms_filter_manager import SmsFilterManager

        if "is_short" in item:
            return bool(item["is_short"])
        return SmsFilterManager.is_short_number(str(item.get("phone") or ""))

    def _filter_and_sort_sms(
        self, items_list: List[Dict[str, Any]], cur_rev: bool
    ) -> List[Tuple[int, Dict[str, Any]]]:
        """Applique le tri, l'onglet actif, le volume et la recherche SMS."""
        s_var = getattr(self, "sms_filter_search_var", None)
        query: str = s_var.get().strip().lower() if s_var is not None else ""
        v_var = getattr(self, "sms_filter_view_var", None)
        view_mode: str = v_var.get() if v_var is not None else "Tous"
        min_msgs: int = self._get_sms_min_messages()
        indexed = sorted(
            enumerate(items_list),
            key=lambda p: sms_sort_key(
                next(reversed(p)), getattr(self, "sms_sort_col", "count")
            ),
            reverse=cur_rev,
        )
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            is_kept: bool = bool(item.get("selected"))
            is_short: bool = self._is_short_sms_item(item)
            if (
                (view_mode == "Gardés" and not is_kept)
                or (view_mode == "Mis de côté" and is_kept)
                or (view_mode == "Numéros courts" and not is_short)
            ):
                continue
            if int(item.get("count", 0)) < min_msgs or not self._matches_search_query(
                query, str(item.get("phone") or ""), str(item.get("display_name") or "")
            ):  # type: ignore[attr-defined]
                continue
            filtered.append((orig_idx, item))
        return filtered

    def _update_sms_summary_widgets(
        self, total_cnt: int, kept_cnt: int, ignored_cnt: int, short_cnt: int
    ) -> None:
        """Met à jour le résumé et les compteurs d'onglets des SMS."""
        if hasattr(self, "sms_filter_summary_var"):
            sum_var = self.sms_filter_summary_var  # type: ignore[attr-defined]
            sum_var.set(
                f"{kept_cnt} conservé(s) (vert) • {ignored_cnt} supprimé(s)"
                f" (rouge) • {short_cnt} numéro(s) court(s) — Total : {total_cnt}."
            )
        tabs = getattr(self, "tabs_sms_view", None)
        if tabs is not None:
            tabs.set_option_labels(
                {
                    "Tous": f"Tous ({total_cnt})",
                    "Gardés": f"Gardés ({kept_cnt})",
                    "Mis de côté": f"Mis de côté ({ignored_cnt})",
                    "Numéros courts": f"Numéros courts ({short_cnt})",
                }
            )

    def _render_sms_filter_tree(self, reset_scroll: bool = False) -> None:
        """Affiche la page courante des numéros SMS en conservant le défilement."""
        if not hasattr(self, "sms_filter_tree"):
            return
        tree = self.sms_filter_tree  # type: ignore[attr-defined]
        saved_y: float = get_tree_yview_top(tree, reset_scroll)
        cols_lbl = {
            "keep": "STATUT",
            "phone": "NUMÉRO DE TÉLÉPHONE",
            "name": "CONTACT ASSOCIÉ",
            "count": "MESSAGES",
        }
        cur_col: str = getattr(self, "sms_sort_col", "count")
        cur_rev: bool = getattr(self, "sms_sort_reverse", True)
        configure_comm_tree_headers(
            tree, cols_lbl, cur_col, cur_rev, self._sort_sms_by_column
        )
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        kept_total: int = sum(1 for it in items_list if it.get("selected"))
        short_total: int = sum(1 for it in items_list if self._is_short_sms_item(it))
        filtered = self._filter_and_sort_sms(items_list, cur_rev)
        for orig_idx, item in self._paginate_and_update_controls(
            filtered,
            "sms_page_index",
            "sms_page_info_var",
            "btn_sms_prev_page",
            "btn_sms_next_page",
        ):  # type: ignore[attr-defined]
            is_kept: bool = bool(item.get("selected"))
            tree.insert(
                "",
                "end",
                iid=str(orig_idx),
                values=(
                    "✓ Garder" if is_kept else "✕ Supprimer",
                    str(item.get("phone") or ""),
                    str(item.get("display_name") or ""),
                    f"{item.get('count', 0)} SMS",
                ),
                tags=("kept" if is_kept else "ignored",),
            )
        restore_tree_scroll(
            tree,
            saved_y,
            reset_scroll,
            self._scroll_tree_to_top,  # type: ignore[attr-defined]
        )
        self._update_sms_summary_widgets(
            len(items_list), kept_total, len(items_list) - kept_total, short_total
        )

    def _set_sms_row_decision(self, idx: int, selected: bool) -> None:
        """Applique la décision garder/exclure en préservant sélection et défilement."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if 0 <= idx < len(items_list):
            tree = getattr(self, "sms_filter_tree", None)
            prev_sel: Tuple[str, ...] = (
                tuple(tree.selection()) if tree is not None else ()
            )
            prev_focus: str = tree.focus() if tree is not None else ""
            items_list[idx]["selected"] = selected
            self._render_sms_filter_tree(reset_scroll=False)
            if tree is not None:
                children = set(tree.get_children())
                valid_sel = tuple(s for s in prev_sel if s in children) or (
                    (str(idx),) if str(idx) in children else ()
                )
                if valid_sel:
                    tree.selection_set(valid_sel)
                target_focus: str = (
                    prev_focus
                    if prev_focus in children
                    else (str(idx) if str(idx) in children else "")
                )
                if target_focus:
                    tree.focus(target_focus)
                    tree.see(target_focus)
            self._persist_sms_filter_now()
