# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_table_helpers.py."""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, List, Optional, Tuple
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.gui_tree_columns import TreeviewColumnLayoutManager


class TreeviewTableHelper:
    """Fournit le formatage des tableaux, cases à cocher, menus contextuels et colonnes."""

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
        """Ajoute une colonne de cases à cocher ☐/☑ synchronisée avec la sélection."""
        if getattr(tree, "_has_sel_checkboxes", False):
            return
        setattr(tree, "_has_sel_checkboxes", True)
        try:
            tree.configure(show="tree headings")
            tree.heading("#0", text="☐", command=lambda: _toggle_all_checks())
            tree.column("#0", width=36, minwidth=36, anchor="center", stretch=False)
        except tk.TclError:
            return

        def _sync_checks(_event: Any = None) -> None:
            """Met à jour les symboles ☐ et ☑ selon la sélection active."""
            try:
                if not tree.winfo_exists():
                    return
                sel_set = set(tree.selection())
                children = tree.get_children()
                for iid in children:
                    tree.item(iid, text="☑" if iid in sel_set else "☐")
                all_checked: bool = bool(children) and len(sel_set) >= len(children)
                tree.heading("#0", text="☑" if all_checked else "☐")
            except tk.TclError:
                pass

        def _toggle_all_checks() -> None:
            """Coche ou décoche toutes les lignes affichées au clic sur l'en-tête."""
            children = tree.get_children()
            if not children:
                return
            if len(tree.selection()) >= len(children):
                tree.selection_remove(children)
            else:
                tree.selection_set(children)
            _sync_checks()

        def _on_checkbox_click(event: Any) -> Optional[str]:
            """Bascule la case à cocher d'une ligne au clic sur la colonne #0."""
            if tree.identify_region(event.x, event.y) == "heading":
                return None
            if tree.identify_column(event.x) != "#0":
                return None
            row_id: str = tree.identify_row(event.y)
            if row_id:
                tree.selection_toggle((row_id,))
                _sync_checks()
                return "break"
            return None

        orig_insert = tree.insert

        def _wrapped_insert(*args: Any, **kwargs: Any) -> Any:
            """Initialise la case ☐ sur chaque nouvelle ligne insérée sans timer."""
            kwargs.setdefault("text", "☐")
            res = orig_insert(*args, **kwargs)
            try:
                tree.heading("#0", text="☐")
            except tk.TclError:
                pass
            return res

        tree.insert = _wrapped_insert  # type: ignore[method-assign]
        tree.bind("<<TreeviewSelect>>", _sync_checks, add="+")
        tree.bind("<Button-1>", _on_checkbox_click, add="+")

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
