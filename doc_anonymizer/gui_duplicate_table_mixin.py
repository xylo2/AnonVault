# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_duplicate_table_mixin.py."""

import os
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List
from doc_anonymizer.gui_duplicate_helpers import DuplicateTableActionsMixin


class GuiDuplicateTableMixin(DuplicateTableActionsMixin):
    """Tableau interactif des doublons avec chemins abrégés et actions."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    @staticmethod
    def _compute_common_parent_dir(paths: List[str]) -> str:
        """Retourne le répertoire parent commun aux chemins fournis."""
        parents: List[str] = [os.path.dirname(p) for p in paths if p]
        if len(parents) < 2:
            return ""
        try:
            common: str = os.path.commonpath(parents)
        except ValueError:
            return ""
        if len(common) <= 3 or common in {"\\", "/"}:
            return ""
        return common

    @staticmethod
    def _format_abbreviated_path(full_path: str, common_root: str) -> str:
        """Abrège un chemin complet relativement à la racine commune."""
        if not common_root:
            return full_path
        try:
            rel: str = os.path.relpath(full_path, common_root)
            if not rel.startswith(".."):
                return f"…{os.sep}{rel}"
        except ValueError:
            pass
        return full_path

    @staticmethod
    def _extract_discriminator_folders(paths: List[str], common_root: str) -> List[str]:
        """Extrait les sous-dossiers discriminants pour le filtrage rapide."""
        folders: List[str] = []
        seen: set[str] = set()
        for fp in paths:
            parent_d: str = os.path.dirname(fp)
            label: str = ""
            if common_root:
                try:
                    rel_d: str = os.path.relpath(parent_d, common_root)
                    if not rel_d.startswith("..") and rel_d != ".":
                        first_seg: str = next(iter(rel_d.split(os.sep)), "")
                        if first_seg:
                            label = first_seg
                except ValueError:
                    pass
            if not label:
                label = os.path.basename(parent_d) or parent_d
            low_l: str = label.lower()
            if label and low_l not in seen:
                seen.add(low_l)
                folders.append(label)
        return folders

    def _apply_loaded_duplicates(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> None:
        """Applique la liste des doublons détectés si le dossier est actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self.duplicate_filter_items = items
        self._render_duplicate_filter_tree()

    def _refresh_duplicate_filter_list(self) -> None:
        """Charge en arrière-plan les doublons détectés (calcul SHA-256)."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        if getattr(self, "duplicate_filter_items", None):
            self._render_duplicate_filter_tree()
            return
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_loaded_duplicates(
                ini_path, self.controller.load_duplicate_file_items(ini_path)
            )
            return
        if getattr(self, "_dups_loading_ini", "") == ini_path:
            return
        self._dups_loading_ini = ini_path
        if hasattr(self, "_set_background_task"):
            self._set_background_task("dups_load", "Analyse des doublons (SHA-256)...")  # type: ignore[attr-defined]
        self._start_duplicate_bg_loader(ini_path)

    def _start_duplicate_bg_loader(self, ini_path: str) -> None:
        """Démarre le thread secondaire de calcul SHA-256 des doublons."""

        def _bg() -> None:
            """Calcule les empreintes SHA-256 hors du thread principal."""
            try:
                loaded = self.controller.load_duplicate_file_items(ini_path)
            except Exception:
                loaded = []

            def _ui() -> None:
                """Finalise le rendu sur le thread Tkinter."""
                self._dups_loading_ini = ""
                if hasattr(self, "_set_background_task"):
                    self._set_background_task("dups_load", "")  # type: ignore[attr-defined]
                self._apply_loaded_duplicates(ini_path, loaded)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()

    def _sync_duplicate_folder_dropdown(self, folders: List[str]) -> None:
        """Met à jour la liste déroulante des dossiers discriminants."""
        combo = getattr(self, "combo_dup_folder", None)
        var = getattr(self, "dup_priority_folder_var", None)
        if combo is None or var is None:
            return
        options: List[str] = folders if folders else ["Aucun sous-dossier"]
        combo.configure(values=options)
        if var.get() not in options:
            var.set(next(iter(options)))

    def _select_all_duplicates(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes de doublons (Ctrl+A)."""
        children = self.duplicate_filter_tree.get_children()  # type: ignore[attr-defined]
        if children:
            self.duplicate_filter_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _toggle_duplicate_row_by_id(self, row_id: str) -> None:
        """Bascule la sélection d'une ligne de doublon identifiée par son index."""
        items_list: List[Dict[str, Any]] = getattr(self, "duplicate_filter_items", [])
        if row_id and row_id.isdigit():
            idx: int = int(row_id)
            if 0 <= idx < len(items_list):
                items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
                self._render_duplicate_filter_tree()
                self.duplicate_filter_tree.selection_remove(  # type: ignore[attr-defined]
                    self.duplicate_filter_tree.selection()  # type: ignore[attr-defined]
                )

    def _toggle_selected_duplicate_filter(self, _event: object = None) -> None:
        """Bascule en lot toutes les lignes de doublons sélectionnées au clavier."""
        sel = self.duplicate_filter_tree.selection()  # type: ignore[attr-defined]
        items_list: List[Dict[str, Any]] = getattr(self, "duplicate_filter_items", [])
        changed: bool = False
        for iid in sel:
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                idx: int = int(iid)
                items_list[idx]["selected"] = not bool(items_list[idx].get("selected"))
                changed = True
        if changed:
            self._render_duplicate_filter_tree()
            self.duplicate_filter_tree.selection_remove(  # type: ignore[attr-defined]
                self.duplicate_filter_tree.selection()  # type: ignore[attr-defined]
            )

    def _set_selected_duplicates_state(self, selected: bool) -> None:
        """Applique l'état garder/ignorer aux lignes sélectionnées dans le tableau."""
        sel = self.duplicate_filter_tree.selection()  # type: ignore[attr-defined]
        items_list: List[Dict[str, Any]] = getattr(self, "duplicate_filter_items", [])
        changed: int = 0
        for iid in sel:
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                items_list[int(iid)]["selected"] = selected
                changed += 1
        if changed > 0:
            self._render_duplicate_filter_tree()
            self.duplicate_filter_tree.selection_remove(  # type: ignore[attr-defined]
                self.duplicate_filter_tree.selection()  # type: ignore[attr-defined]
            )
            lbl: str = "conservé(s)" if selected else "ignoré(s)"
            self.status_var.set(f"{changed} doublon(s) marqué(s) comme {lbl}.")

    def _reset_default_duplicates_selection(self) -> None:
        """Conserve par défaut le premier fichier de chaque groupe de doublons."""
        seen_groups: set[str] = set()
        for item in getattr(self, "duplicate_filter_items", []):
            gid: str = str(item.get("group_id") or "")
            if gid not in seen_groups:
                seen_groups.add(gid)
                item["selected"] = True
            else:
                item["selected"] = False
        self._render_duplicate_filter_tree()

    def _save_duplicates_and_continue(self) -> None:
        """Enregistre la sélection des doublons et passe à l'étape Contacts."""
        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "duplicate_filter_items", [])
        if ini_path:
            kept, ignored = self.controller.save_duplicate_file_selection(
                ini_path, items_list
            )
            self.status_var.set(
                f"Doublons enregistrés : {kept} conservé(s), {ignored} ignoré(s)."
            )
        self._show_page("setup")  # type: ignore[attr-defined]
