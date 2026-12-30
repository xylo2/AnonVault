# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""
Actions utilisateur sur les contacts : aperçu, tri-state, renommage, fusion.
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

    def _selected_contact_indices(self) -> List[int]:
        """Retourne les indices valides des contacts sélectionnés."""
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        tree = getattr(self, "contacts_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        return [
            int(s) for s in sel if str(s).isdigit() and 0 <= int(s) < len(items_list)
        ]

    def _open_contact_preview_dialog(self) -> None:
        """Ouvre la modale d'aperçu du contact et de ses sources (Étape 2)."""
        from doc_anonymizer.gui_contact_preview_dialog import (
            ContactSourcePreviewDialog,
        )

        me: Any = self
        indices: List[int] = self._selected_contact_indices()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        if not indices:
            messagebox.showinfo(
                "Sélection requise",
                "Sélectionnez un contact dans le tableau pour afficher son aperçu.",
            )
            return
        item: Dict[str, Any] = items_list[next(iter(indices))]
        ini_path: str = self.current_ini_var.get()
        src_files: List[str] = (
            self.controller.list_contact_catalog_files(ini_path)
            if ini_path and hasattr(self.controller, "list_contact_catalog_files")
            else []
        )

        def _on_dec(decision: str) -> None:
            """Applique la décision choisie depuis la modale d'aperçu."""
            item["decision"] = decision
            item["selected"] = decision != "ignore"
            me._render_contact_filter_tree(reset_scroll=False)
            me._persist_contact_filter_now()

        ContactSourcePreviewDialog(
            me, item=item, source_files=src_files, on_decision=_on_dec
        )

    def _cycle_contact_indices(self, indices: List[int]) -> bool:
        """Fait cycler l'état tri-state des contacts d'indices donnés."""
        me: Any = self
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        cycle = {"undecided": "keep", "keep": "ignore", "ignore": "undecided"}
        changed: bool = False
        for idx in indices:
            if 0 <= idx < len(items_list):
                nxt: str = cycle[me._contact_decision(items_list[idx])]
                items_list[idx]["decision"] = nxt
                items_list[idx]["selected"] = nxt != "ignore"
                changed = True
        return changed

    def _toggle_contact_row_by_id(self, row_id: str) -> None:
        """Fait cycler l'état d'un contact : À trier -> Garder -> Mis de côté."""
        me: Any = self
        if row_id and row_id.isdigit() and self._cycle_contact_indices([int(row_id)]):
            me._render_contact_filter_tree()
            me.contacts_filter_tree.selection_remove(
                me.contacts_filter_tree.selection()
            )
            me._schedule_debounced_save(
                "_contact_save_after_id", me._persist_contact_filter_now
            )

    def _toggle_selected_contact_filter(self, _event: object = None) -> None:
        """Fait cycler l'état des contacts sélectionnés via la barre d'espace."""
        me: Any = self
        if self._cycle_contact_indices(self._selected_contact_indices()):
            me._render_contact_filter_tree()
            me.contacts_filter_tree.selection_remove(
                me.contacts_filter_tree.selection()
            )
            me._schedule_debounced_save(
                "_contact_save_after_id", me._persist_contact_filter_now
            )

    def _apply_contact_decision_batch(self, decision: str) -> None:
        """Applique une décision aux lignes sélectionnées (ou à tout le filtre)."""
        me: Any = self
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        tree = getattr(self, "contacts_filter_tree", None)
        targets: List[int] = self._selected_contact_indices() or [
            orig_idx for orig_idx, _ in me._iter_filtered_contacts()
        ]
        for idx in targets:
            items_list[idx]["decision"] = decision
            items_list[idx]["selected"] = decision != "ignore"
        me._render_contact_filter_tree()
        if tree is not None:
            tree.selection_remove(tree.selection())
        me._persist_contact_filter_now()

    def _set_all_contacts_selected(
        self, selected: bool, exclusive: bool = False
    ) -> None:
        """Garde ou met de côté en masse les contacts correspondant aux filtres."""
        me: Any = self
        matched_set = {orig_idx for orig_idx, _ in me._iter_filtered_contacts()}
        for idx, item in enumerate(getattr(self, "contact_filter_items", [])):
            if idx in matched_set:
                item["decision"] = "keep" if selected else "ignore"
                item["selected"] = selected
            elif exclusive and selected:
                item["decision"] = "ignore"
                item["selected"] = False
        me._render_contact_filter_tree()
        tree = getattr(self, "contacts_filter_tree", None)
        if tree is not None:
            tree.selection_remove(tree.selection())
        me._persist_contact_filter_now()

    def _rename_selected_contact_ui(self) -> None:
        """Renomme le contact sélectionné et met à jour son alias."""
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        chosen = [items_list[idx] for idx in self._selected_contact_indices()]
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
            parent=me,
        )
        if new_name and new_name.strip() and new_name.strip() != old_name:
            self.controller.rename_contact_item(ini_path, target, new_name.strip())
            me._refresh_contact_filter_list()
            self.status_var.set(
                f"Contact renommé : « {old_name} » -> « {new_name.strip()} »."
            )

    def _merge_selected_contacts_ui(self) -> None:
        """Fusionne les contacts sélectionnés sous un même nom unifié."""
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        chosen = [items_list[idx] for idx in self._selected_contact_indices()]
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
            parent=me,
        )
        if new_name and new_name.strip():
            merged_lbl = self.controller.merge_contact_items(
                ini_path, chosen, new_name.strip(), items_list
            )
            if merged_lbl:
                me._refresh_contact_filter_list()
                self.status_var.set(
                    f"{len(chosen)} contact(s) fusionné(s) sous « {merged_lbl} »."
                )

    def _apply_local_split_in_memory(
        self, ini_path: str, selected_indices: List[int]
    ) -> int:
        """Applique la défusion en mémoire et met à jour le cache disque."""
        from contact_normalizer.contact_grouping_service import ContactGroupingService
        from doc_anonymizer.contact_items_cache import ContactItemsDiskCache

        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        if not ini_path or not hasattr(self.controller, "resolve_workspace_paths"):
            return 0
        paths = self.controller.resolve_workspace_paths(ini_path)
        svc = ContactGroupingService(paths)
        idx_set = set(selected_indices)
        new_items: List[Dict[str, Any]] = []
        total_split: int = 0
        for idx, it in enumerate(items_list):
            idents = [
                str(x).strip() for x in it.get("identifiers", []) if str(x).strip()
            ]
            if idx not in idx_set or len(idents) < 2:
                new_items.append(it)
                continue
            parts = svc.apply_overrides_to_items([it])
            total_split += len(parts)
            new_items.extend(parts)
        if total_split > 0:
            self.contact_filter_items = sorted(
                new_items, key=lambda x: str(x.get("display_name") or "").lower()
            )
            try:
                imp = self.controller._contact_importer(ini_path)
                sig = ContactItemsDiskCache.compute_signature(
                    paths, imp.list_contact_files()
                )
                ContactItemsDiskCache.save(paths, sig, self.contact_filter_items)
            except Exception:
                pass
        return total_split

    def _split_selected_contact_ui(self) -> None:
        """Défusionne le contact sélectionné en fiches distinctes par coordonnée."""
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel_indices: List[int] = self._selected_contact_indices()
        chosen = [items_list[idx] for idx in sel_indices]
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
        if self._apply_local_split_in_memory(ini_path, sel_indices) > 0:
            me._render_contact_filter_tree(reset_scroll=False)
        else:
            me._refresh_contact_filter_list()
        self.status_var.set(
            f"Contact défusionné en {total_split} fiche(s) distincte(s)."
        )

    def _select_all_visible_contacts(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes affichées sur la page courante (Ctrl+A)."""
        tree = getattr(self, "contacts_filter_tree", None)
        if tree is not None and tree.get_children():
            tree.selection_set(tree.get_children())
        return "break"

    def _save_contact_filter_and_continue(self) -> None:
        """Enregistre la sélection et passe directement à l'étape 3 (SMS)."""
        me: Any = self
        me._persist_contact_filter_now()
        ini_path: str = self.current_ini_var.get()
        was_rev: bool = bool(getattr(self, "_reviewing_discovered_contacts", False))
        self._reviewing_discovered_contacts = False
        if was_rev and ini_path:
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
                "Voulez-vous relancer immédiatement l'anonymisation ?",
            ):
                me._start_job("reset_anonymize_only")
                return
        me._show_page("sms")
