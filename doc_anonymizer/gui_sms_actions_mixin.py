# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions interactives et modales sur les correspondants SMS (Étape 3)."""

import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List


class GuiSmsActionsMixin:
    """Fournit l'aperçu, l'association de contact et les actions groupées SMS."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _open_sms_assign_contact_dialog(self) -> None:
        """Ouvre la modale d'association ou de création de contact pour un SMS."""
        from doc_anonymizer.gui_sms_link_dialog import SmsContactAssignDialog

        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo(
                "Sélection requise",
                "Sélectionnez un correspondant SMS dans le tableau.",
            )
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        idx: int = int(iid)
        phone: str = str(items_list[idx].get("phone") or "")
        ini_path: str = self.current_ini_var.get()
        contacts: List[Dict[str, Any]] = getattr(
            self, "contact_filter_items", None
        ) or (self.controller.load_contact_filter_items(ini_path) if ini_path else [])

        def _apply_linked(assigned_name: str) -> None:
            """Met à jour immédiatement la ligne SMS et le carnet après liaison."""
            if not assigned_name:
                return
            items_list[idx]["display_name"] = assigned_name
            items_list[idx]["selected"] = True
            self._render_sms_filter_tree()  # type: ignore[attr-defined]
            self._persist_sms_filter_now()  # type: ignore[attr-defined]
            if ini_path:
                self.contact_filter_items = self.controller.load_contact_filter_items(
                    ini_path
                )
            self.status_var.set(f"Numéro {phone} associé à « {assigned_name} ».")

        SmsContactAssignDialog(
            self,  # type: ignore[arg-type]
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

        tree = getattr(self, "sms_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            messagebox.showinfo(
                "Sélection requise",
                "Sélectionnez un correspondant SMS dans le tableau.",
            )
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
        xml_files: List[str] = (
            self.controller.list_sms_export_files(ini_path) if ini_path else []
        )
        preview_data = SmsPreviewService.load_preview_messages(xml_files, phone)
        SmsConversationPreviewDialog(
            self,
            phone=phone,
            display_name=disp,
            preview_data=preview_data,  # type: ignore[arg-type]
            on_keep=lambda: self._set_sms_row_decision(idx, True),  # type: ignore[attr-defined]
            on_exclude=lambda: self._set_sms_row_decision(idx, False),  # type: ignore[attr-defined]
        )

    def _toggle_sms_row_by_id(self, row_id: str) -> None:
        """Inverse l'état sélectionné d'une ligne SMS."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
            self._render_sms_filter_tree()  # type: ignore[attr-defined]
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save(
                "_sms_save_after_id", self._persist_sms_filter_now
            )  # type: ignore[attr-defined]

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
            self._render_sms_filter_tree()  # type: ignore[attr-defined]
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save(
                "_sms_save_after_id", self._persist_sms_filter_now
            )  # type: ignore[attr-defined]

    def _deselect_short_sms_numbers(self) -> None:
        """Désélectionne en masse les numéros SMS courts."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        changed: int = sum(
            1
            for it in items_list
            if self._is_short_sms_item(it) and it.get("selected")  # type: ignore[attr-defined]
        )
        for item in items_list:
            if self._is_short_sms_item(item) and item.get("selected"):  # type: ignore[attr-defined]
                item["selected"] = False
        self._render_sms_filter_tree()  # type: ignore[attr-defined]
        self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_sms_filter_now()  # type: ignore[attr-defined]
        self.status_var.set(f"{changed} numéro(s) court(s) désélectionné(s).")

    def _set_all_sms_numbers_selected(
        self, selected: bool, exclusive: bool = False
    ) -> None:
        """Coche ou décoche les numéros SMS sélectionnés (ou tous ceux visibles)."""
        items_list: List[Dict[str, Any]] = getattr(self, "sms_filter_items", [])
        sel = (
            self.sms_filter_tree.selection() if hasattr(self, "sms_filter_tree") else ()
        )  # type: ignore[attr-defined]
        if sel and not exclusive:
            for iid in sel:
                if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                    items_list[int(iid)]["selected"] = selected
        else:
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
            min_msgs: int = self._get_sms_min_messages()  # type: ignore[attr-defined]
            for item in items_list:
                in_view: bool = (
                    view_mode != "Numéros courts" or self._is_short_sms_item(item)
                )  # type: ignore[attr-defined]
                matches_q: bool = self._matches_search_query(
                    query,
                    str(item.get("phone") or ""),
                    str(item.get("display_name") or ""),
                )  # type: ignore[attr-defined]
                if in_view and int(item.get("count", 0)) >= min_msgs and matches_q:
                    item["selected"] = selected
                elif exclusive and selected:
                    item["selected"] = False
        self._render_sms_filter_tree()  # type: ignore[attr-defined]
        if hasattr(self, "sms_filter_tree"):
            self.sms_filter_tree.selection_remove(self.sms_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_sms_filter_now()  # type: ignore[attr-defined]

    def _save_sms_filter_and_continue(self) -> None:
        """Enregistre la sélection SMS et passe à l'étape 4 (Messageries)."""
        self._persist_sms_filter_now()  # type: ignore[attr-defined]
        self._show_page("chats")  # type: ignore[attr-defined]
