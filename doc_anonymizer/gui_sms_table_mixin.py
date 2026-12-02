# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_sms_table_mixin.py."""
import os
import re
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Tuple


class GuiSmsTableMixin:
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
        self.sms_sort_reverse = (not cur_rev) if cur_col == col_id else (col_id == "count")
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
            is_generic: bool = name_low.startswith(("[numéro court]", "correspondant sms"))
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
        """Affiche la page courante des numéros SMS dans le Treeview."""
        if not hasattr(self, "sms_filter_tree"):
            return
        tree = self.sms_filter_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
        cols_lbl = {"keep": "STATUT", "phone": "NUMÉRO DE TÉLÉPHONE", "name": "CONTACT ASSOCIÉ", "count": "MESSAGES"}
        cur_col: str = getattr(self, "sms_sort_col", "count")
        cur_rev: bool = getattr(self, "sms_sort_reverse", True)
        for col_id, base_lbl in cols_lbl.items():
            arrow: str = (" ▼" if cur_rev else " ▲") if cur_col == col_id else ""
            tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_sms_by_column(c))
        query: str = self.sms_filter_search_var.get().strip().lower() if hasattr(self, "sms_filter_search_var") else ""  # type: ignore[attr-defined]
        view_mode: str = self.sms_filter_view_var.get() if hasattr(self, "sms_filter_view_var") else "Tous"  # type: ignore[attr-defined]
        min_msgs: int = self._get_sms_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        kept_total: int = sum(1 for it in items_list if it.get("selected"))
        short_total: int = sum(1 for it in items_list if self._is_short_sms_item(it))
        ignored_total: int = len(items_list) - kept_total
        indexed = sorted(enumerate(items_list), key=lambda pair: self._sms_sort_key(next(reversed(pair))), reverse=cur_rev)
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            is_kept: bool = bool(item.get("selected"))
            is_short: bool = self._is_short_sms_item(item)
            if (view_mode == "Gardés" and not is_kept) or (view_mode == "Mis de côté" and is_kept) or (view_mode == "Numéros courts" and not is_short):
                continue
            if int(item.get("count", 0)) < min_msgs or not self._matches_search_query(query, str(item.get("phone") or ""), str(item.get("display_name") or "")):  # type: ignore[attr-defined]
                continue
            filtered.append((orig_idx, item))
        for orig_idx, item in self._paginate_and_update_controls(filtered, "sms_page_index", "sms_page_info_var", "btn_sms_prev_page", "btn_sms_next_page"):  # type: ignore[attr-defined]
            is_kept = bool(item.get("selected"))
            tree.insert("", "end", iid=str(orig_idx), values=("✓ Garder" if is_kept else "✕ Supprimer", str(item.get("phone") or ""), str(item.get("display_name") or ""), f"{item.get('count', 0)} SMS"), tags=("kept" if is_kept else "ignored",))
        if reset_scroll:
            self._scroll_tree_to_top(tree)  # type: ignore[attr-defined]
        if hasattr(self, "sms_filter_summary_var"):
            self.sms_filter_summary_var.set(f"{kept_total} conservé(s) (vert) • {ignored_total} supprimé(s) (rouge) • {short_total} numéro(s) court(s) — Total : {len(items_list)}.")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_sms_view"):
            self.tabs_sms_view.set_option_labels({"Tous": f"Tous ({len(items_list)})", "Gardés": f"Gardés ({kept_total})", "Mis de côté": f"Mis de côté ({ignored_total})", "Numéros courts": f"Numéros courts ({short_total})"})  # type: ignore[attr-defined]

    def _set_sms_row_decision(self, idx: int, selected: bool) -> None:
        """Applique la décision garder/exclure à un numéro SMS et sauvegarde."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if 0 <= idx < len(items_list):
            items_list[idx]["selected"] = selected
            self._render_sms_filter_tree()
            self._persist_sms_filter_now()

    def _open_sms_assign_contact_dialog(self) -> None:
        """Ouvre la modale d'association ou de création de contact pour un SMS."""
        from doc_anonymizer.gui_sms_link_dialog import SmsContactAssignDialog

        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo("Sélection requise", "Sélectionnez un correspondant SMS dans le tableau.")
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        phone: str = str(items_list[idx].get("phone") or "")
        ini_path: str = self.current_ini_var.get()
        contacts: List[Dict[str, Any]] = (
            getattr(self, "contact_filter_items", None)
            or (self.controller.load_contact_filter_items(ini_path) if ini_path else [])
        )

        def _apply_linked(assigned_name: str) -> None:
            """Met à jour immédiatement la ligne SMS et le carnet après liaison."""
            if not assigned_name:
                return
            items_list[idx]["display_name"] = assigned_name
            items_list[idx]["selected"] = True
            self._render_sms_filter_tree()
            self._persist_sms_filter_now()
            if ini_path:
                self.contact_filter_items = self.controller.load_contact_filter_items(ini_path)
            self.status_var.set(f"Numéro {phone} associé à « {assigned_name} ».")

        SmsContactAssignDialog(
            self,  # type: ignore[arg-type]
            phone=phone,
            contacts=contacts,
            on_assign_existing=lambda c: _apply_linked(
                self.controller.assign_sms_phone_to_contact(ini_path, phone, c, contacts)
            ),
            on_create_new=lambda name: _apply_linked(
                self.controller.create_contact_for_sms_phone(ini_path, phone, name)
            ),
        )
    def _open_sms_preview_dialog(self) -> None:
        """Ouvre la modale d'aperçu des premiers et derniers SMS du correspondant."""
        from doc_anonymizer.gui_sms_preview_dialog import SmsConversationPreviewDialog
        from doc_anonymizer.sms_preview_service import SmsPreviewService

        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo("Sélection requise", "Sélectionnez un correspondant SMS dans le tableau.")
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        item = items_list[idx]
        phone: str = str(item.get("phone") or "")
        disp: str = str(item.get("display_name") or phone)
        ini_path: str = self.current_ini_var.get()
        xml_files: List[str] = self.controller.list_sms_export_files(ini_path) if ini_path else []
        preview_data = SmsPreviewService.load_preview_messages(xml_files, phone)
        SmsConversationPreviewDialog(
            self, phone=phone, display_name=disp, preview_data=preview_data,  # type: ignore[arg-type]
            on_keep=lambda: self._set_sms_row_decision(idx, True),
            on_exclude=lambda: self._set_sms_row_decision(idx, False),
        )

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
        """Inverse en lot tous les numéros SMS sélectionnés au clavier."""
        sel = self.sms_filter_tree.selection()  # type: ignore[attr-defined]
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        changed: bool = False
        for iid in sel:
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                idx: int = int(iid)
                items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
                changed = True
        if changed:
            self._render_sms_filter_tree()
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_sms_save_after_id", self._persist_sms_filter_now)  # type: ignore[attr-defined]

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
        """Coche ou décoche les numéros SMS sélectionnés (ou tous ceux visibles)."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        sel = self.sms_filter_tree.selection() if hasattr(self, "sms_filter_tree") else ()  # type: ignore[attr-defined]
        if sel and not exclusive:
            for iid in sel:
                if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                    items_list[int(iid)]["selected"] = selected
        else:
            query: str = self.sms_filter_search_var.get().strip().lower() if hasattr(self, "sms_filter_search_var") else ""  # type: ignore[attr-defined]
            view_mode: str = self.sms_filter_view_var.get() if hasattr(self, "sms_filter_view_var") else "Tous"  # type: ignore[attr-defined]
            min_msgs: int = self._get_sms_min_messages()
            for item in items_list:
                in_view: bool = view_mode != "Numéros courts" or self._is_short_sms_item(item)
                matches_q: bool = self._matches_search_query(query, str(item.get("phone") or ""), str(item.get("display_name") or ""))  # type: ignore[attr-defined]
                if in_view and int(item.get("count", 0)) >= min_msgs and matches_q:
                    item["selected"] = selected
                elif exclusive and selected:
                    item["selected"] = False
        self._render_sms_filter_tree()
        if hasattr(self, "sms_filter_tree"):
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_sms_filter_now()

    def _save_sms_filter_and_continue(self) -> None:
        """Enregistre la sélection SMS et passe à l'étape 4 (Messageries)."""
        self._persist_sms_filter_now()
        self._show_page("chats")  # type: ignore[attr-defined]
