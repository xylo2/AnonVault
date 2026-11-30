# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_sms_table_mixin.py."""
import os
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple


class GuiSmsTableMixin:
    """Tableau filtrable, paginé et triable des numéros et contacts SMS."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _apply_loaded_sms_data(self, ini_path: str, xml_list: List[str], items: List[Dict[str, Any]]) -> None:
        """Applique les numéros SMS chargés dans l'interface si le dossier est actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self.sms_files_summary_var.set(  # type: ignore[attr-defined]
            f"Exports SMS (.xml) détectés ({len(xml_list)}) : {', '.join(os.path.basename(p) for p in xml_list[:5])}"
            if xml_list else "Exports SMS (.xml) détectés : aucun."
        )
        self.sms_page_index: int = 0
        self.sms_filter_items = items
        self._render_sms_filter_tree()

    def _refresh_sms_number_list(self) -> None:
        """Charge les numéros SMS en arrière-plan ou en mode synchrone de test."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        is_sync: bool = (getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_loaded_sms_data(ini_path, self.controller.list_sms_export_files(ini_path), self.controller.load_sms_number_filter_items(ini_path))
            return
        if getattr(self, "_sms_loading_ini", "") == ini_path:
            return
        self._sms_loading_ini = ini_path
        if hasattr(self, "sms_files_summary_var"):
            self.sms_files_summary_var.set("Analyse des exports SMS en cours...")  # type: ignore[attr-defined]
        if hasattr(self, "_set_background_task"):
            self._set_background_task("sms_load", "Analyse des exports SMS et comptage des messages...")  # type: ignore[attr-defined]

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
            kept: int = self.controller.save_sms_number_filter_selection(ini_path, self.sms_filter_items)
            self.status_var.set(f"Numéros SMS enregistrés : {kept} numéro(s) conservé(s).")

    def _get_sms_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné pour les SMS."""
        raw: str = self.sms_min_msg_var.get() if hasattr(self, "sms_min_msg_var") else ""  # type: ignore[attr-defined]
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_sms_view_changed(self) -> None:
        """Réinitialise la pagination lors d'un changement de filtre SMS."""
        self.sms_page_index = 0
        self._render_sms_filter_tree()

    def _change_sms_page(self, delta: int) -> None:
        """Change la page courante du tableau des SMS."""
        self.sms_page_index = max(0, getattr(self, "sms_page_index", 0) + delta)
        self._render_sms_filter_tree()

    def _on_sms_search_typed(self, _event: object = None) -> None:
        """Filtre la liste des numéros SMS lors de la saisie."""
        if hasattr(self, "ent_sms_search"):
            self.sms_filter_search_var.set(self.ent_sms_search.get())  # type: ignore[attr-defined]
        self.sms_page_index = 0
        self._render_sms_filter_tree()

    def _sort_sms_by_column(self, col_id: str) -> None:
        """Trie les numéros SMS selon la colonne cliquée."""
        self.sms_sort_reverse = (not getattr(self, "sms_sort_reverse", True)) if getattr(self, "sms_sort_col", "count") == col_id else (col_id == "count")
        self.sms_sort_col = col_id
        self.sms_page_index = 0
        self._render_sms_filter_tree()

    def _sms_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne SMS."""
        phone_low, name_low, cnt = str(item.get("phone") or "").lower(), str(item.get("display_name") or "").lower(), int(item.get("count", 0))
        sort_c: str = getattr(self, "sms_sort_col", "count")
        if sort_c == "keep": return (0 if item.get("selected") else 1, -cnt, phone_low)
        if sort_c == "phone": return (phone_low, -cnt)
        if sort_c == "name": return (name_low.startswith(("[numéro court]", "correspondant sms")), name_low, -cnt)
        return (cnt, phone_low)

    @staticmethod
    def _is_short_sms_item(item: Dict[str, Any]) -> bool:
        """Indique si un élément SMS correspond à un numéro court."""
        from doc_anonymizer.sms_filter_manager import SmsFilterManager
        return bool(item["is_short"]) if "is_short" in item else SmsFilterManager.is_short_number(str(item.get("phone") or ""))

    def _render_sms_filter_tree(self) -> None:
        """Affiche la page courante des numéros SMS dans le Treeview."""
        if not hasattr(self, "sms_filter_tree"): return
        for iid in self.sms_filter_tree.get_children(): self.sms_filter_tree.delete(iid)  # type: ignore[attr-defined]
        self.sms_filter_tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")  # type: ignore[attr-defined]
        self.sms_filter_tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")  # type: ignore[attr-defined]
        for col_id, base_lbl in {"keep": "STATUT", "phone": "NUMÉRO DE TÉLÉPHONE", "name": "CONTACT ASSOCIÉ", "count": "MESSAGES"}.items():
            arrow: str = (" ▼" if getattr(self, "sms_sort_reverse", True) else " ▲") if getattr(self, "sms_sort_col", "count") == col_id else ""
            self.sms_filter_tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_sms_by_column(c))  # type: ignore[attr-defined]
        query: str = self.sms_filter_search_var.get().strip().lower() if hasattr(self, "sms_filter_search_var") else ""  # type: ignore[attr-defined]
        view_mode: str = self.sms_filter_view_var.get() if hasattr(self, "sms_filter_view_var") else "Tous"  # type: ignore[attr-defined]
        min_msgs: int = self._get_sms_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        kept_total: int = sum(1 for it in items_list if it.get("selected"))
        short_total: int = sum(1 for it in items_list if self._is_short_sms_item(it))
        ignored_total: int = len(items_list) - kept_total
        indexed = list(enumerate(items_list))
        indexed.sort(key=lambda pair: self._sms_sort_key(next(reversed(pair))), reverse=getattr(self, "sms_sort_reverse", True))
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            is_kept, is_short = bool(item.get("selected")), self._is_short_sms_item(item)
            if (view_mode == "Gardés" and not is_kept) or (view_mode == "Mis de côté" and is_kept) or (view_mode == "Numéros courts" and not is_short) or int(item.get("count", 0)) < min_msgs: continue
            if not self._matches_search_query(query, str(item.get("phone") or ""), str(item.get("display_name") or "")): continue  # type: ignore[attr-defined]
            filtered.append((orig_idx, item))
        for orig_idx, item in self._paginate_and_update_controls(filtered, "sms_page_index", "sms_page_info_var", "btn_sms_prev_page", "btn_sms_next_page"):  # type: ignore[attr-defined]
            is_kept = bool(item.get("selected"))
            self.sms_filter_tree.insert("", "end", iid=str(orig_idx), values=("✓ Garder" if is_kept else "✕ Supprimer", str(item.get("phone") or ""), str(item.get("display_name") or ""), f"{item.get('count', 0)} SMS"), tags=("kept" if is_kept else "ignored",))  # type: ignore[attr-defined]
        if hasattr(self, "sms_filter_summary_var"):
            self.sms_filter_summary_var.set(f"{kept_total} conservé(s) (vert) • {ignored_total} supprimé(s) (rouge) • {short_total} numéro(s) court(s) — Total : {len(items_list)}.")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_sms_view"):
            self.tabs_sms_view.set_option_labels({"Tous": f"Tous ({len(items_list)})", "Gardés": f"Gardés ({kept_total})", "Mis de côté": f"Mis de côté ({ignored_total})", "Numéros courts": f"Numéros courts ({short_total})"})  # type: ignore[attr-defined]

    def _toggle_sms_row_by_id(self, row_id: str) -> None:
        """Inverse l'état sélectionné d'une ligne SMS."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
            self._render_sms_filter_tree()
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_sms_save_after_id", self._persist_sms_filter_now)  # type: ignore[attr-defined]

    def _toggle_selected_sms_filter(self, _event: object = None) -> None:
        """Inverse le numéro SMS sélectionné au clavier."""
        sel = self.sms_filter_tree.selection()  # type: ignore[attr-defined]
        if sel: self._toggle_sms_row_by_id(next(iter(sel)))

    def _deselect_short_sms_numbers(self) -> None:
        """Désélectionne en masse les numéros SMS courts."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        changed: int = sum(1 for it in items_list if self._is_short_sms_item(it) and it.get("selected"))
        for item in items_list:
            if self._is_short_sms_item(item) and item.get("selected"):
                item["selected"] = False
        self._render_sms_filter_tree()
        self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_sms_filter_now()
        self.status_var.set(f"{changed} numéro(s) court(s) désélectionné(s).")

    def _set_all_sms_numbers_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Coche ou décoche en masse les numéros SMS visibles."""
        query: str = self.sms_filter_search_var.get().strip().lower() if hasattr(self, "sms_filter_search_var") else ""  # type: ignore[attr-defined]
        view_mode: str = self.sms_filter_view_var.get() if hasattr(self, "sms_filter_view_var") else "Tous"  # type: ignore[attr-defined]
        min_msgs: int = self._get_sms_min_messages()
        for item in getattr(self, "sms_filter_items", []):
            in_view: bool = (view_mode != "Numéros courts") or self._is_short_sms_item(item)
            if in_view and int(item.get("count", 0)) >= min_msgs and self._matches_search_query(query, str(item.get("phone") or ""), str(item.get("display_name") or "")):  # type: ignore[attr-defined]
                item["selected"] = selected
            elif exclusive and selected:
                item["selected"] = False
        self._render_sms_filter_tree()
        self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_sms_filter_now()

    def _save_sms_filter_and_continue(self) -> None:
        """Enregistre la sélection SMS et passe à l'étape 4 (Messageries)."""
        self._persist_sms_filter_now()
        self._show_page("chats")  # type: ignore[attr-defined]
