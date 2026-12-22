# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""
Actions utilisateur sur les contacts : cycle tri-state, renommage, fusion et défusion.
"""

import os
import tkinter as tk
from tkinter import messagebox, simpledialog
from typing import Any, Dict, List


class GuiContactActionsMixin:
    """Fournit les actions interactives et contextuelles sur les contacts."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _cycle_contact_indices(self, indices: List[int]) -> bool:
        """Fait cycler l'état tri-state des contacts d'indices donnés."""
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        cycle: Dict[str, str] = {
            "undecided": "keep",
            "keep": "ignore",
            "ignore": "undecided",
        }
        changed: bool = False
        for idx in indices:
            if 0 <= idx < len(items_list):
                cur: str = self._contact_decision(items_list[idx])  # type: ignore[attr-defined]
                nxt: str = cycle[cur]
                items_list[idx]["decision"] = nxt
                items_list[idx]["selected"] = nxt != "ignore"
                changed = True
        return changed

    def _toggle_contact_row_by_id(self, row_id: str) -> None:
        """Fait cycler l'état d'un contact : À trier -> Garder -> Mis de côté."""
        if row_id and row_id.isdigit() and self._cycle_contact_indices([int(row_id)]):
            self._render_contact_filter_tree()  # type: ignore[attr-defined]
            self.contacts_filter_tree.selection_remove(
                self.contacts_filter_tree.selection()
            )  # type: ignore[attr-defined]
            self._schedule_debounced_save(
                "_contact_save_after_id", self._persist_contact_filter_now
            )  # type: ignore[attr-defined]

    def _toggle_selected_contact_filter(self, _event: object = None) -> None:
        """Fait cycler l'état des contacts sélectionnés via la barre d'espace."""
        sel = self.contacts_filter_tree.selection()  # type: ignore[attr-defined]
        indices: List[int] = [int(i) for i in sel if str(i).isdigit()]
        if self._cycle_contact_indices(indices):
            self._render_contact_filter_tree()  # type: ignore[attr-defined]
            self.contacts_filter_tree.selection_remove(
                self.contacts_filter_tree.selection()
            )  # type: ignore[attr-defined]
            self._schedule_debounced_save(
                "_contact_save_after_id", self._persist_contact_filter_now
            )  # type: ignore[attr-defined]

    def _apply_contact_decision_batch(self, decision: str) -> None:
        """Applique une décision aux lignes sélectionnées (ou à tout le filtre)."""
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = (
            self.contacts_filter_tree.selection()
            if hasattr(self, "contacts_filter_tree")
            else ()
        )  # type: ignore[attr-defined]
        targets: List[int] = (
            [int(i) for i in sel if str(i).isdigit() and 0 <= int(i) < len(items_list)]
            if sel
            else [orig_idx for orig_idx, _ in self._iter_filtered_contacts()]  # type: ignore[attr-defined]
        )
        for idx in targets:
            items_list[idx]["decision"] = decision
            items_list[idx]["selected"] = decision != "ignore"
        self._render_contact_filter_tree()  # type: ignore[attr-defined]
        if hasattr(self, "contacts_filter_tree"):
            self.contacts_filter_tree.selection_remove(
                self.contacts_filter_tree.selection()
            )  # type: ignore[attr-defined]
        self._persist_contact_filter_now()  # type: ignore[attr-defined]

    def _set_all_contacts_selected(
        self, selected: bool, exclusive: bool = False
    ) -> None:
        """
        Garde ou met de côté en masse les contacts correspondant aux filtres actifs.
        """
        matched_set = {orig_idx for orig_idx, _ in self._iter_filtered_contacts()}  # type: ignore[attr-defined]
        for idx, item in enumerate(getattr(self, "contact_filter_items", [])):
            if idx in matched_set:
                item["decision"] = "keep" if selected else "ignore"
                item["selected"] = selected
            elif exclusive and selected:
                item["decision"] = "ignore"
                item["selected"] = False
        self._render_contact_filter_tree()  # type: ignore[attr-defined]
        if hasattr(self, "contacts_filter_tree"):
            self.contacts_filter_tree.selection_remove(
                self.contacts_filter_tree.selection()
            )  # type: ignore[attr-defined]
        self._persist_contact_filter_now()  # type: ignore[attr-defined]

    def _rename_selected_contact_ui(self) -> None:
        """Renomme le contact sélectionné et met à jour son alias."""
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = (
            self.contacts_filter_tree.selection()
            if hasattr(self, "contacts_filter_tree")
            else ()
        )  # type: ignore[attr-defined]
        chosen = [
            items_list[int(i)]
            for i in sel
            if str(i).isdigit() and 0 <= int(i) < len(items_list)
        ]
        if len(chosen) != 1:
            messagebox.showinfo(
                "Sélection unique requise", "Sélectionnez un seul contact à renommer."
            )
            return
        target = next(iter(chosen))
        old_name: str = str(target.get("display_name") or "").strip()
        new_name = simpledialog.askstring(
            "Renommer le contact",
            "Nouveau nom / libellé :",
            initialvalue=old_name,
            parent=self,
        )  # type: ignore[arg-type]
        if new_name and new_name.strip() and new_name.strip() != old_name:
            self.controller.rename_contact_item(ini_path, target, new_name.strip())
            self._refresh_contact_filter_list()  # type: ignore[attr-defined]
            self.status_var.set(
                f"Contact renommé : « {old_name} » -> « {new_name.strip()} »."
            )

    def _merge_selected_contacts_ui(self) -> None:
        """Fusionne les contacts sélectionnés sous un même nom unifié."""
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = (
            self.contacts_filter_tree.selection()
            if hasattr(self, "contacts_filter_tree")
            else ()
        )  # type: ignore[attr-defined]
        chosen = [
            items_list[int(i)]
            for i in sel
            if str(i).isdigit() and 0 <= int(i) < len(items_list)
        ]
        if len(chosen) < 2:
            messagebox.showinfo(
                "Sélection multiple requise",
                "Sélectionnez au moins 2 contacts à fusionner.",
            )
            return
        default_name: str = str(next(iter(chosen)).get("display_name") or "").strip()
        new_name = simpledialog.askstring(
            "Fusionner les contacts",
            "Nom unifié :",
            initialvalue=default_name,
            parent=self,
        )  # type: ignore[arg-type]
        if new_name and new_name.strip():
            merged_lbl = self.controller.merge_contact_items(
                ini_path, chosen, new_name.strip(), items_list
            )
            if merged_lbl:
                self._refresh_contact_filter_list()  # type: ignore[attr-defined]
                self.status_var.set(
                    f"{len(chosen)} contact(s) fusionné(s) sous « {merged_lbl} »."
                )

    def _split_selected_contact_ui(self) -> None:
        """Défusionne le contact sélectionné en fiches distinctes par coordonnée."""
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = (
            self.contacts_filter_tree.selection()
            if hasattr(self, "contacts_filter_tree")
            else ()
        )  # type: ignore[attr-defined]
        chosen = [
            items_list[int(i)]
            for i in sel
            if str(i).isdigit() and 0 <= int(i) < len(items_list)
        ]
        if not chosen:
            messagebox.showinfo(
                "Sélection requise", "Sélectionnez un contact fusionné à défusionner."
            )
            return
        total_split: int = sum(
            self.controller.split_contact_item(ini_path, it, items_list)
            for it in chosen
        )
        if total_split == 0:
            messagebox.showinfo(
                "Défusion impossible", "Ce contact ne contient qu'une seule coordonnée."
            )
            return
        self._refresh_contact_filter_list()  # type: ignore[attr-defined]
        self.status_var.set(
            f"Contact défusionné en {total_split} fiche(s) distincte(s)."
        )

    def _select_all_visible_contacts(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes affichées sur la page courante (Ctrl+A)."""
        if hasattr(self, "contacts_filter_tree"):
            children = self.contacts_filter_tree.get_children()  # type: ignore[attr-defined]
            if children:
                self.contacts_filter_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _save_contact_filter_and_continue(self) -> None:
        """Enregistre la sélection et passe directement à l'étape 3 (SMS)."""
        self._persist_contact_filter_now()  # type: ignore[attr-defined]
        ini_path: str = self.current_ini_var.get()
        was_reviewing: bool = bool(
            getattr(self, "_reviewing_discovered_contacts", False)
        )
        self._reviewing_discovered_contacts = False
        if was_reviewing and ini_path:
            res_dir: str = self.controller.resolve_workspace_paths(ini_path).get(
                "results_dir", ""
            )
            has_lots: bool = os.path.isdir(res_dir) and any(
                e.startswith(("batch_", "lot_")) for e in os.listdir(res_dir)
            )
            if has_lots and messagebox.askyesno(
                "Relancer l'anonymisation ?",
                "Vos modifications sur les contacts découverts ont été"
                " enregistrées.\n\n"
                "Voulez-vous relancer immédiatement l'anonymisation avec ces règles"
                " mises à jour ?",
            ):
                self._start_job("reset_anonymize_only")  # type: ignore[attr-defined]
                return
        self._show_page("sms")  # type: ignore[attr-defined]
