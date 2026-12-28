# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction de la barre latérale fixe et de l'en-tête principal."""

import tkinter as tk
from typing import Any
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def build_header_zoom_controls(host: Any, header: tk.Frame) -> None:
    """Construit les boutons de zoom texte A- / 100 % / A+."""
    zoom_bar = tk.Frame(header, bg=UI_COLORS["card"])
    zoom_bar.pack(side="right", padx=(8, 0))
    init_pct: str = f"{int(round(_gw.UI_FONT_SCALE * 100))} %"
    host.btn_zoom_out = make_styled_button(
        zoom_bar,
        text="A-",
        command=lambda: host._adjust_font_scale(-0.1),
        variant="secondary",
        tooltip="Réduire la taille du texte (Ctrl + -)",
    )
    host.btn_zoom_reset = make_styled_button(
        zoom_bar,
        text=init_pct,
        command=host._reset_font_scale,
        variant="secondary",
        tooltip="Rétablir la taille du texte à 100 % (Ctrl + 0)",
    )
    host.btn_zoom_in = make_styled_button(
        zoom_bar,
        text="A+",
        command=lambda: host._adjust_font_scale(0.1),
        variant="secondary",
        tooltip="Agrandir la taille du texte (Ctrl + +)",
    )
    for btn, w_px in (
        (host.btn_zoom_out, 36),
        (host.btn_zoom_reset, 54),
        (host.btn_zoom_in, 36),
    ):
        btn.configure(width=w_px)
        if hasattr(btn, "_base_width"):
            btn._base_width = w_px
        btn.pack(side="left", padx=(0, 3))


def build_sidebar_shell(host: Any, root_shell: tk.Frame) -> None:
    """Construit la barre latérale fixe et ses boutons utilitaires."""
    host.sidebar = tk.Frame(root_shell, bg=UI_COLORS["sidebar"], width=236)
    host.sidebar.pack(side="left", fill="y")
    host.sidebar.pack_propagate(False)
    brand = tk.Frame(host.sidebar, bg=UI_COLORS["sidebar"], padx=14, pady=12)
    brand.pack(fill="x")
    lbl_br = tk.Label(
        brand,
        text="AnonVault",
        bg=UI_COLORS["sidebar"],
        fg="#ffffff",
        font=("Segoe UI", scaled_size(14), "bold"),
    )
    lbl_br.pack(anchor="w")
    register_scalable_font(lbl_br, "Segoe UI", 14, "bold")
    host.sidebar_ws_var = tk.StringVar(value="Aucun dossier ouvert")
    lbl_ws = tk.Label(
        brand,
        textvariable=host.sidebar_ws_var,
        bg=UI_COLORS["sidebar"],
        fg="#93c5fd",
        font=("Segoe UI", scaled_size(8), "bold"),
        wraplength=205,
        justify="left",
    )
    lbl_ws.pack(anchor="w", pady=(3, 0))
    register_scalable_font(lbl_ws, "Segoe UI", 8, "bold")
    footer_sb = tk.Frame(host.sidebar, bg=UI_COLORS["sidebar"], padx=10, pady=8)
    footer_sb.pack(side="bottom", fill="x")
    host.btn_workspace_settings = make_styled_button(
        footer_sb,
        text="Paramètres du dossier...",
        command=host._open_workspace_settings_dialog,
        variant="secondary",
    )
    make_styled_button(
        footer_sb,
        text="Guide d'export...",
        command=host._show_export_guide_popup,
        variant="secondary",
    ).pack(fill="x", pady=(4, 0))
    make_styled_button(
        footer_sb,
        text="Lecteur d'écran",
        command=host._toggle_screen_reader_mode,
        variant="secondary",
    ).pack(fill="x", pady=(4, 0))
    host.sidebar_nav_frame = tk.Frame(host.sidebar, bg=UI_COLORS["sidebar"])
    host.sidebar_nav_frame.pack(fill="both", expand=True, pady=(2, 4))


def build_app_shell(host: Any) -> None:
    """Construit la barre latérale fixe et la zone de contenu principale."""
    root_shell = tk.Frame(host, bg=UI_COLORS["bg"])
    root_shell.pack(fill="both", expand=True)
    build_sidebar_shell(host, root_shell)
    content_area = tk.Frame(root_shell, bg=UI_COLORS["bg"])
    content_area.pack(side="left", fill="both", expand=True)
    header = tk.Frame(
        content_area,
        bg=UI_COLORS["card"],
        height=64,
        padx=18,
        pady=8,
        highlightbackground=UI_COLORS["border"],
        highlightthickness=1,
    )
    header.pack(fill="x")
    header.pack_propagate(False)
    build_header_zoom_controls(host, header)
    hdr_titles = tk.Frame(header, bg=UI_COLORS["card"])
    hdr_titles.pack(side="left", fill="both", expand=True)
    host.header_title_var = tk.StringVar(value="")
    lbl_ht = tk.Label(
        hdr_titles,
        textvariable=host.header_title_var,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["text"],
        font=("Segoe UI", scaled_size(14), "bold"),
    )
    lbl_ht.pack(anchor="w")
    register_scalable_font(lbl_ht, "Segoe UI", 14, "bold")
    host.header_sub_var = tk.StringVar(value="")
    lbl_hs = tk.Label(
        hdr_titles,
        textvariable=host.header_sub_var,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["muted"],
        font=("Segoe UI", scaled_size(9)),
    )
    lbl_hs.pack(anchor="w", pady=(2, 0))
    register_scalable_font(lbl_hs, "Segoe UI", 9, "normal")
    host._build_status_bars_and_pages(content_area)
