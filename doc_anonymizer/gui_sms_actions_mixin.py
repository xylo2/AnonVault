# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions interactives, modales et chargement sur les SMS (Étape 3)."""

import os
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.gui_loading_banner import set_loading_banner_state


class GuiSmsActionsMixin:
    """Fournit le bandeau unifié, l'aperçu, l'association et les actions SMS."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _toggle_sms_loading_banner(
        self,
        active: bool,
        message: str = "",
        progress: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Affiche ou masque le bandeau unifié de l'Étape 3."""
        if hasattr(self, "sms_loading_box"):
            set_loading_banner_state(
                self.sms_loading_box,  # type: ignore[attr-defined]
                self.sms_loading_text_var,  # type: ignore[attr-defined]
                self.sms_loading_pbar,  # type: ignore[attr-defined]
                active=active,
                message=message,
                before_widget=getattr(self, "sms_filter_bars_anchor", None),
                progress=progress,
            )

    def _apply_loaded_sms_data(
        self, ini_path: str, xml_list: List[str], items: List[Dict[str, Any]]
    ) -> None:
        """Applique les numéros SMS chargés dans l'interface."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self._toggle_sms_loading_banner(False)
        names_preview: str = ", ".join(os.path.basename(p) for p in xml_list[:5])
        summary_txt: str = (
            f"Exports SMS (.xml) détectés ({len(xml_list)}) : {names_preview}"
            if xml_list
            else "Exports SMS (.xml) détectés : aucun."
        )
        self.sms_files_summary_var.set(summary_txt)  # type: ignore[attr-defined]
        self.sms_page_index: int = 0
        self.sms_filter_items = items
        render_fn = self._render_sms_filter_tree  # type: ignore[attr-defined]
        render_fn(reset_scroll=True)

    def _open_sms_assign_contact_dialog(self) -> None:
        """Ouvre la modale d'association ou de création de contact pour un SMS."""
        from doc_anonymizer.gui_sms_link_dialog import SmsContactAssignDialog

        me: Any = self
        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo(
                "Sélection requise",
                "Sélectionnez un correspondant SMS dans le tableau.",
            )
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        phone: str = str(items_list[idx].get("phone") or "")
        ini_path: str = self.current_ini_var.get()
        contacts: List[Dict[str, Any]] = getattr(
            self, "contact_filter_items", None
        ) or (
            self.controller.load_contact_filter_items(ini_path) if ini_path else list()
        )

        def _apply_linked(assigned_name: str) -> None:
            """Met à jour immédiatement la ligne SMS et le carnet après liaison."""
            if not assigned_name:
                return
            items_list[idx]["display_name"] = assigned_name
            items_list[idx]["selected"] = True
            me._render_sms_filter_tree()
            me._persist_sms_filter_now()
            if ini_path:
                self.contact_filter_items = self.controller.load_contact_filter_items(
                    ini_path
                )
            self.status_var.set(f"Numéro {phone} associé à « {assigned_name} ».")

        SmsContactAssignDialog(
            me,
            phone=phone,
            contacts=contacts,
            on_assign_existing=lambda c: _apply_linked(
                self.controller.assign_sms_phone_to_contact(
                    ini_path, phone, c, contacts
                )
            ),
            on_create_new=lambda name: _apply_linked(
                self.controller.create_contact_for_sms_phone(ini_path, phone, name)
            ),
        )

    def _open_sms_preview_dialog(self) -> None:
        """Ouvre la modale d'aperçu des premiers et derniers SMS du correspondant."""
        from doc_anonymizer.gui_sms_preview_dialog import SmsConversationPreviewDialog
        from doc_anonymizer.sms_preview_service import SmsPreviewService

        me: Any = self
        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo(
                "Sélection requise",
                "Sélectionnez un correspondant SMS dans le tableau.",
            )
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        item = items_list[idx]
        phone: str = str(item.get("phone") or "")
        disp: str = str(item.get("display_name") or phone)
        ini_path: str = self.current_ini_var.get()
        xml_files: List[str] = (
            self.controller.list_sms_export_files(ini_path) if ini_path else list()
        )
        preview_data = SmsPreviewService.load_preview_messages(xml_files, phone)
        SmsConversationPreviewDialog(
            me,
            phone=phone,
            display_name=disp,
            preview_data=preview_data,
            on_keep=lambda: me._set_sms_row_decision(idx, True),
            on_exclude=lambda: me._set_sms_row_decision(idx, False),
        )

    def _toggle_sms_row_by_id(self, row_id: str) -> None:
        """Inverse l'état sélectionné d'une ligne SMS."""
        me: Any = self
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
            me._render_sms_filter_tree()
            tree = me.sms_filter_tree
            tree.selection_remove(tree.selection())
            me._schedule_debounced_save(
                "_sms_save_after_id", me._persist_sms_filter_now
            )

    def _toggle_selected_sms_filter(self, _event: object = None) -> None:
        """Inverse en lot tous les numéros SMS sélectionnés au clavier."""
        me: Any = self
        tree = me.sms_filter_tree
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        changed: bool = False
        for iid in tree.selection():
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                idx: int = int(iid)
                items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
                changed = True
        if changed:
            me._render_sms_filter_tree()
            tree.selection_remove(tree.selection())
            me._schedule_debounced_save(
                "_sms_save_after_id", me._persist_sms_filter_now
            )

    def _deselect_short_sms_numbers(self) -> None:
        """Désélectionne en masse les numéros SMS courts."""
        me: Any = self
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        changed: int = 0
        for item in items_list:
            if me._is_short_sms_item(item) and item.get("selected"):
                item["selected"] = False
                changed += 1
        me._render_sms_filter_tree()
        tree = me.sms_filter_tree
        tree.selection_remove(tree.selection())
        me._persist_sms_filter_now()
        self.status_var.set(f"{changed} numéro(s) court(s) désélectionné(s).")

    def _set_all_sms_numbers_selected(
        self, selected: bool, exclusive: bool = False
    ) -> None:
        """Coche ou décoche les numéros SMS sélectionnés (ou tous ceux visibles)."""
        me: Any = self
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", list())
        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if sel and not exclusive:
            for iid in sel:
                if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                    items_list[int(iid)]["selected"] = selected
        else:
            s_var = getattr(self, "sms_filter_search_var", None)
            query: str = s_var.get().strip().lower() if s_var is not None else ""
            v_var = getattr(self, "sms_filter_view_var", None)
            view_mode: str = v_var.get() if v_var is not None else "Tous"
            min_msgs: int = me._get_sms_min_messages()
            for item in items_list:
                in_view: bool = view_mode != "Numéros courts" or me._is_short_sms_item(
                    item
                )
                matches_q: bool = me._matches_search_query(
                    query,
                    str(item.get("phone") or ""),
                    str(item.get("display_name") or ""),
                )
                if in_view and int(item.get("count", 0)) >= min_msgs and matches_q:
                    item["selected"] = selected
                elif exclusive and selected:
                    item["selected"] = False
        me._render_sms_filter_tree()
        if tree is not None:
            tree.selection_remove(tree.selection())
        me._persist_sms_filter_now()

    def _save_sms_filter_and_continue(self) -> None:
        """Enregistre la sélection SMS et passe à l'étape 4 (Messageries)."""
        me: Any = self
        me._persist_sms_filter_now()
        me._show_page("chats")
