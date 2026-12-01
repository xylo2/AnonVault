# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_table_helpers.py."""
import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.gui_tree_columns import TreeviewColumnLayoutManager


class TreeviewTableHelper:
    """Fournit la protection trackpad, le formatage des tableaux et la gestion des colonnes."""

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
        """Empêche toute bascule sur scroll, glisser ou Maj/Ctrl+Clic de sélection."""
        TreeviewColumnLayoutManager.install_global_hook()
        TreeviewColumnLayoutManager.attach_to_tree(tree)
        state: Dict[str, Any] = {"last_scroll": 0.0, "press_xy": None, "dragged": False}

        def _on_scroll(_event: Any = None) -> None:
            """Mémorise l'instant du dernier défilement molette/trackpad."""
            state["last_scroll"] = time.monotonic()

        def _on_press(event: Any) -> None:
            """Mémorise la position initiale du clic."""
            state["press_xy"] = (event.x, event.y)
            state["dragged"] = False

        def _on_motion(event: Any) -> None:
            """Marque l'action comme un glisser si le curseur s'est déplacé."""
            px_py = state.get("press_xy")
            if px_py is not None:
                px, py = px_py
                if abs(event.x - px) > 4 or abs(event.y - py) > 4:
                    state["dragged"] = True

        def _on_release(event: Any) -> None:
            """Bascule la ligne au clic simple sans Maj/Ctrl ni glisser."""
            if tree.identify_region(event.x, event.y) == "heading":
                return
            if state.get("dragged"):
                state["dragged"] = False
                return
            if (time.monotonic() - float(state.get("last_scroll", 0.0))) < 0.25:
                return
            ev_state: int = int(getattr(event, "state", 0) or 0)
            is_extended: bool = str(tree.cget("selectmode")) == "extended"
            if is_extended and (ev_state & 0x0005) != 0:
                return
            row_id: str = tree.identify_row(event.y)
            if row_id:
                on_toggle_row(row_id)

        tree.bind("<MouseWheel>", _on_scroll, add="+")
        tree.bind("<Button-4>", _on_scroll, add="+")
        tree.bind("<Button-5>", _on_scroll, add="+")
        tree.bind("<ButtonPress-1>", _on_press, add="+")
        tree.bind("<B1-Motion>", _on_motion, add="+")
        tree.bind("<ButtonRelease-1>", _on_release, add="+")
