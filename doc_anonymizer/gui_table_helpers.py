# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Aides de formatage, cases à cocher et menus contextuels pour Treeview."""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, List, Optional, Tuple
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.gui_tree_columns import TreeviewColumnLayoutManager
from doc_anonymizer.gui_tree_selection import install_selection_checkboxes


class TreeviewTableHelper:
    """Fournit formatage, cases à cocher, sélection glissée et menus."""

    @staticmethod
    def format_phone_display(raw_phone: str) -> str:
        """Formate un numéro FR en paires lisibles (ex: 0612345678 -> 06 12 34 56 78)."""
        norm: str = normalize_phone_identifier(raw_phone)
        if len(norm) == 10 and norm.startswith("0") and norm.isdigit():
            return " ".join(norm[i : i + 2] for i in range(0, 10, 2))
        return norm

    @staticmethod
    def extract_contact_domains(identifiers: List[str]) -> List[str]:
        """Extrait la liste ordonnée et dédoublonnée des domaines e-mail."""
        domains: List[str] = []
        seen: set[str] = set()
        for raw_id in identifiers:
            clean_id: str = str(raw_id).lstrip("* ").strip().lower()
            if "@" in clean_id:
                _, dom_raw = clean_id.split("@", 1)
                dom: str = dom_raw.strip()
                if dom and dom not in seen:
                    seen.add(dom)
                    domains.append(dom)
        return domains

    @classmethod
    def split_contact_identifiers(cls, identifiers: List[str]) -> Tuple[str, str]:
        """Sépare proprement numéros de téléphone et adresses e-mail sans doublon."""
        phones: List[str] = []
        emails: List[str] = []
        seen_norms: set[str] = set()
        for raw_id in identifiers:
            clean_id: str = str(raw_id).lstrip("* ").strip()
            if not clean_id:
                continue
            if "@" in clean_id:
                low_m: str = clean_id.lower()
                if low_m not in seen_norms:
                    seen_norms.add(low_m)
                    emails.append(clean_id)
            else:
                norm_p: str = normalize_phone_identifier(clean_id)
                if not norm_p or not any(ch.isdigit() for ch in norm_p):
                    continue
                if norm_p not in seen_norms:
                    seen_norms.add(norm_p)
                    phones.append(cls.format_phone_display(norm_p))
        return "  •  ".join(phones), "  •  ".join(emails)

    @staticmethod
    def enable_selection_checkboxes(tree: ttk.Treeview) -> None:
        """Ajoute la colonne compacte de cases ☐/☑ et la sélection Espace+Flèches."""
        install_selection_checkboxes(tree)
    @staticmethod
    def bind_row_context_menu(
        tree: ttk.Treeview,
        actions_builder: Callable[[Tuple[str, ...]], List[Optional[Tuple[str, Callable[[], Any]]]]],
    ) -> None:
        """Associe un menu contextuel clic droit (<Button-3>) sur les lignes du tableau."""

        def _on_right_click(event: Any) -> Optional[str]:
            """Ouvre le menu contextuel des actions disponibles sur la sélection."""
            if tree.identify_region(event.x, event.y) == "heading":
                return None
            row_id: str = tree.identify_row(event.y)
            if not row_id:
                return None
            current_sel: Tuple[str, ...] = tuple(tree.selection())
            if row_id not in current_sel:
                tree.selection_set((row_id,))
                tree.focus(row_id)
                current_sel = (row_id,)
            items = actions_builder(current_sel)
            if not items:
                return "break"
            menu = tk.Menu(tree, tearoff=0)
            for entry in items:
                if entry is None:
                    menu.add_separator()
                else:
                    lbl, cb = entry
                    menu.add_command(label=lbl, command=cb)
            setattr(tree, "_active_row_menu", menu)
            try:
                menu.tk_popup(int(event.x_root), int(event.y_root))
            except tk.TclError:
                pass
            return "break"

        tree.bind("<Button-3>", _on_right_click, add="+")

    @staticmethod
    def bind_trackpad_safe_toggle(
        tree: ttk.Treeview, on_toggle_row: Callable[[str], None]
    ) -> None:
        """Active les cases à cocher et bascule le statut uniquement au double-clic."""
        TreeviewColumnLayoutManager.install_global_hook()
        TreeviewColumnLayoutManager.attach_to_tree(tree)
        TreeviewTableHelper.enable_selection_checkboxes(tree)

        def _on_double_click(event: Any) -> Optional[str]:
            """Bascule le statut de la ligne au double-clic gauche."""
            region: str = tree.identify_region(event.x, event.y)
            if region in {"heading", "separator"}:
                return None
            if tree.identify_column(event.x) == "#0":
                return None
            row_id: str = tree.identify_row(event.y)
            if row_id:
                on_toggle_row(row_id)
                return "break"
            return None

        tree.bind("<Double-Button-1>", _on_double_click, add="+")
