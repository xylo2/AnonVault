# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gabarit commun des bandeaux fixes et barres de navigation des écrans."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Optional, Tuple
import desktop_app_kit as _gw
from desktop_app_kit import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.gui_loading_banner import create_loading_banner


def attach_fixed_page_banner(
    host: Any,
    fallback_parent: tk.Frame,
    page_key: str,
    initial_text: str,
) -> Tuple[tk.Frame, tk.StringVar, ttk.Progressbar]:
    """Crée un bandeau de chargement dans le conteneur fixe hors du Canvas."""
    banner_parent = getattr(host, "page_loading_host", None) or fallback_parent
    box, txt_var, pbar = create_loading_banner(banner_parent, initial_text)
    setattr(box, "_owner_page", page_key)
    return box, txt_var, pbar


def bind_live_search_entry(
    host: Any,
    entry_widget: Any,
    on_typed_fn: Callable[[], None],
) -> None:
    """Relie saisie, collage et perte de focus d'une barre de recherche."""
    for seq in (
        "<KeyRelease>",
        "<FocusOut>",
        "<<Paste>>",
        "<Control-v>",
        "<Control-V>",
    ):
        entry_widget.bind(
            seq,
            lambda _e: host.after_idle(on_typed_fn),
            add="+",
        )


def build_step_footer_nav(
    page: Any,
    back_label: str,
    on_back: Callable[[], Any],
    next_label: str,
    on_next: Callable[[], Any],
    pad_top: int = 6,
    extra_right_btn: Optional[Tuple[str, Callable[[], Any], str]] = None,
) -> tk.Frame:
    """Construit la barre de navigation standard Retour / Suivant d'une étape."""
    use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
    nav_row = tk.Frame(page, bg=UI_COLORS["bg"])
    nav_row.pack(fill="x", pady=(pad_top, 0))
    make_styled_button(
        nav_row, text=back_label, command=on_back, variant="secondary"
    ).pack(side="left")
    if use_ctk and ctk is not None:
        btn_next = ctk.CTkButton(
            nav_row,
            text=next_label,
            command=on_next,
            fg_color=UI_COLORS["primary"],
            hover_color=UI_COLORS["primary_hover"],
            text_color="#ffffff",
            corner_radius=10,
            height=40,
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        register_scalable_font(btn_next, "Segoe UI", 11, "bold")
        btn_next.pack(side="right")
    else:
        make_styled_button(
            nav_row, text=next_label, command=on_next, variant="primary"
        ).pack(side="right")
    if extra_right_btn is not None:
        ex_lbl, ex_cmd, ex_var = extra_right_btn
        make_styled_button(nav_row, text=ex_lbl, command=ex_cmd, variant=ex_var).pack(
            side="right", padx=(0, 8)
        )
    return nav_row
