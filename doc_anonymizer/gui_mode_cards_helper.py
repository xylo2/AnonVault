# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Constructeur des cartes de sélection de mode (IA vs Avocat) à l'Étape 5."""

import tkinter as tk
from typing import Callable
from doc_anonymizer.gui_widgets import UI_COLORS, ctk, make_styled_button


def build_ctk_mode_card(
    grid: tk.Frame,
    column: int,
    padx: tuple,
    accent: str,
    eyebrow: str,
    title: str,
    description: str,
    button_text: str,
    variant: str,
    on_click: Callable[[], None],
) -> None:
    """Construit une carte CustomTkinter pour le choix du workflow."""
    assert ctk is not None
    card = ctk.CTkFrame(
        grid,
        fg_color="#ffffff",
        border_width=2,
        border_color=accent,
        corner_radius=14,
    )
    card.grid(row=0, column=column, sticky="nsew", padx=padx)
    ctk.CTkLabel(
        card, text=eyebrow, text_color=accent, font=("Segoe UI", 10, "bold")
    ).pack(anchor="w", padx=18, pady=(14, 0))
    ctk.CTkLabel(
        card, text=title, text_color="#0f172a", font=("Segoe UI", 14, "bold")
    ).pack(anchor="w", padx=18, pady=(2, 8))
    ctk.CTkLabel(
        card,
        text=description,
        text_color="#334155",
        font=("Segoe UI", 10),
        justify="left",
        wraplength=310,
    ).pack(anchor="w", padx=18, pady=(0, 14))
    btn = make_styled_button(card, text=button_text, command=on_click, variant=variant)
    btn.pack(anchor="w", padx=18, pady=(0, 16))


def build_tk_mode_card(
    grid: tk.Frame,
    column: int,
    padx: tuple,
    accent: str,
    eyebrow: str,
    title: str,
    description: str,
    button_text: str,
    variant: str,
    on_click: Callable[[], None],
) -> None:
    """Construit une carte Tkinter native accessible pour le choix du workflow."""
    card = tk.Frame(
        grid,
        bg=UI_COLORS["card"],
        highlightbackground=accent,
        highlightthickness=2,
        padx=16,
        pady=14,
    )
    card.grid(row=0, column=column, sticky="nsew", padx=padx)
    tk.Label(
        card,
        text=eyebrow,
        bg=UI_COLORS["card"],
        fg=accent,
        font=("Segoe UI", 9, "bold"),
    ).pack(anchor="w")
    tk.Label(
        card,
        text=title,
        bg=UI_COLORS["card"],
        fg="#0f172a",
        font=("Segoe UI", 12, "bold"),
    ).pack(anchor="w", pady=(2, 6))
    tk.Label(
        card,
        text=description,
        bg=UI_COLORS["card"],
        fg="#334155",
        font=("Segoe UI", 9),
        justify="left",
    ).pack(anchor="w", pady=(0, 12))
    btn = make_styled_button(card, text=button_text, command=on_click, variant=variant)
    btn.pack(anchor="w")
