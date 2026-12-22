# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tableau filtrable, paginé et triable des numéros SMS (Étape 3)."""

import os
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple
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
        self.sms_files_summary_var.set(summary_txt)  # type: ignore[attr-defined]
        self.sms_page_index: int = 0
        self.sms_filter_items = items
        self._render_sms_filter_tree(reset_scroll=True)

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
            self.sms_files_summary_var.set("Analyse des exports SMS en cours...")  # type: ignore[attr-defined]
        if hasattr(self, "_set_background_task"):
            self._set_background_task("sms_load", "Analyse des exports SMS...")  # type: ignore[attr-defined]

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
                if hasattr(self, "_set_background_task"):
                    self._set_background_task("sms_load", "")  # type: ignore[attr-defined]
                self._apply_loaded_sms_data(ini_path, s_files, s_items)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()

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
            self.sms_filter_search_var.set(self.ent_sms_search.get())  # type: ignore[attr-defined]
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
        phone_low: str = str(item.get("phone") or "").lower()
        name_low: str = str(item.get("display_name") or "").lower()
        cnt: int = int(item.get("count", 0))
        sort_c: str = getattr(self, "sms_sort_col", "count")
        if sort_c == "keep":
            return (0 if item.get("selected") else 1, -cnt, phone_low)
        if sort_c == "phone":
            return (phone_low, -cnt)
        if sort_c == "name":
            is_generic: bool = name_low.startswith(
                ("[numéro court]", "correspondant sms")
            )
            return (is_generic, name_low, -cnt)
        return (cnt, phone_low)

    @staticmethod
    def _is_short_sms_item(item: Dict[str, Any]) -> bool:
        """Indique si un élément SMS correspond à un numéro court."""
        from doc_anonymizer.sms_filter_manager import SmsFilterManager

        if "is_short" in item:
            return bool(item["is_short"])
        return SmsFilterManager.is_short_number(str(item.get("phone") or ""))

    def _render_sms_filter_tree(self, reset_scroll: bool = False) -> None:
        """Affiche la page courante des numéros SMS en conservant le défilement."""
        if not hasattr(self, "sms_filter_tree"):
            return
        tree = self.sms_filter_tree  # type: ignore[attr-defined]
        saved_y: float = 0.0
        if not reset_scroll and hasattr(tree, "yview"):
            try:
                y_pos = tree.yview()
                if y_pos:
                    saved_y = float(next(iter(y_pos)))
            except (tk.TclError, ValueError, TypeError):
                saved_y = 0.0
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
        cols_lbl = {
            "keep": "STATUT",
            "phone": "NUMÉRO DE TÉLÉPHONE",
            "name": "CONTACT ASSOCIÉ",
            "count": "MESSAGES",
        }
        cur_col: str = getattr(self, "sms_sort_col", "count")
        cur_rev: bool = getattr(self, "sms_sort_reverse", True)
        for col_id, base_lbl in cols_lbl.items():
            arrow: str = (" ▼" if cur_rev else " ▲") if cur_col == col_id else ""
            tree.heading(
                col_id,
                text=f"{base_lbl}{arrow}",
                command=lambda c=col_id: self._sort_sms_by_column(c),
            )
        query: str = (
            self.sms_filter_search_var.get().strip().lower()
            if hasattr(self, "sms_filter_search_var")
            else ""
        )  # type: ignore[attr-defined]
        view_mode: str = (
            self.sms_filter_view_var.get()
            if hasattr(self, "sms_filter_view_var")
            else "Tous"
        )  # type: ignore[attr-defined]
        min_msgs: int = self._get_sms_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        kept_total: int = sum(1 for it in items_list if it.get("selected"))
        short_total: int = sum(1 for it in items_list if self._is_short_sms_item(it))
        ignored_total: int = len(items_list) - kept_total
        indexed = sorted(
            enumerate(items_list),
            key=lambda pair: self._sms_sort_key(next(reversed(pair))),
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
        for orig_idx, item in self._paginate_and_update_controls(
            filtered,
            "sms_page_index",
            "sms_page_info_var",
            "btn_sms_prev_page",
            "btn_sms_next_page",
        ):  # type: ignore[attr-defined]
            is_kept = bool(item.get("selected"))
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
        if reset_scroll:
            self._scroll_tree_to_top(tree)  # type: ignore[attr-defined]
        elif saved_y > 0.0 and hasattr(tree, "yview_moveto"):
            try:
                tree.yview_moveto(saved_y)
            except tk.TclError:
                pass
        if hasattr(self, "sms_filter_summary_var"):
            self.sms_filter_summary_var.set(
                (
                    f"{kept_total} conservé(s) (vert) • {ignored_total} supprimé(s)"
                    f" (rouge) • {short_total} numéro(s) court(s) — Total :"
                    f" {len(items_list)}."  # fmt: skip
                )
            )  # type: ignore[attr-defined]
        if hasattr(self, "tabs_sms_view"):
            self.tabs_sms_view.set_option_labels(
                {
                    "Tous": f"Tous ({len(items_list)})",
                    "Gardés": f"Gardés ({kept_total})",
                    "Mis de côté": f"Mis de côté ({ignored_total})",
                    "Numéros courts": f"Numéros courts ({short_total})",
                }
            )  # type: ignore[attr-defined]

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
