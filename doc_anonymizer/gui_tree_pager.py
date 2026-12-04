# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction du tableau Treeview paginé avec ascenseurs adaptatifs."""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional, Tuple
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def build_paginated_treeview(
    parent_card: tk.Frame,
    columns: Tuple[str, ...],
    headers: Tuple[Tuple[str, str, int, str, Callable[[], None]], ...],
    on_toggle_row: Callable[[str], None],
    on_space: Callable[[Any], None],
    on_prev: Callable[[], None],
    on_next: Callable[[], None],
    selectmode: str = "extended",
) -> Tuple[ttk.Treeview, tk.StringVar, Any, Any]:
    """Construit un tableau Treeview paginé laissant visible la barre inférieure."""
    box = tk.Frame(
        parent_card,
        bg=UI_COLORS["card"],
        highlightbackground=UI_COLORS["border"],
        highlightthickness=1,
    )
    box.pack(fill="both", expand=True, pady=(0, 6))
    box.grid_rowconfigure(0, weight=1)
    box.grid_columnconfigure(0, weight=1)
    tree = ttk.Treeview(
        box,
        columns=columns,
        show="headings",
        selectmode=selectmode,
        style="Modern.Treeview",
        height=6,
    )
    for col_id, lbl, width, anchor, sort_cb in headers:
        tree.heading(col_id, text=lbl, command=sort_cb)
        tree.column(col_id, width=width, minwidth=40, anchor=anchor)  # type: ignore[arg-type]
    sb_y = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
    sb_x = ttk.Scrollbar(box, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sb_y.set, xscrollcommand=sb_x.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sb_y.grid(row=0, column=1, sticky="ns")
    sb_x.grid(row=1, column=0, sticky="ew")
    TreeviewTableHelper.bind_trackpad_safe_toggle(tree, on_toggle_row)
    def _handle_space(ev: Any) -> Optional[str]:
        """Ignore la bascule si Espace vient d'étendre la sélection."""
        state = getattr(tree, "_space_drag_state", None)
        if isinstance(state, dict) and state.get("moved"):
            return "break"
        on_space(ev)
        return None

    tree.bind("<space>", _handle_space)

    def _select_all(_event: Any = None) -> str:
        """Sélectionne toutes les lignes de la page courante (Ctrl+A)."""
        children = tree.get_children()
        if children:
            tree.selection_set(children)
        return "break"

    tree.bind("<Control-a>", _select_all)
    tree.bind("<Control-A>", _select_all)
    pager = tk.Frame(parent_card, bg=UI_COLORS["card"])
    pager.pack(fill="x")
    info_var = tk.StringVar(value="Page 1 / 1")
    lbl_p = tk.Label(
        pager,
        textvariable=info_var,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["muted"],
        font=("Segoe UI", scaled_size(8)),
    )
    lbl_p.pack(side="left")
    register_scalable_font(lbl_p, "Segoe UI", 8, "normal")
    btn_next = make_styled_button(pager, text="Suivant >", command=on_next, variant="secondary")
    btn_next.pack(side="right", padx=(4, 0))
    btn_prev = make_styled_button(pager, text="< Précédent", command=on_prev, variant="secondary")
    btn_prev.pack(side="right")
    return tree, info_var, btn_prev, btn_next
