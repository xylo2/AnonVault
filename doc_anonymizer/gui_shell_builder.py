# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction de la barre latérale fixe et de l'en-tête principal."""

import tkinter as tk
from typing import Any
from desktop_app_kit import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
    theme as _dak_theme,
)


def compute_sidebar_width(scale: float) -> int:
    """Calcule la largeur adaptée du menu latéral selon le facteur de zoom."""
    return int(round(236 * max(0.8, float(scale))))


def toggle_sidebar_panel(host: Any) -> None:
    """Replie ou déplie le menu latéral gauche et rafraîchit le défilement."""
    sidebar = getattr(host, "sidebar", None)
    if sidebar is None:
        return
    collapsed: bool = not bool(getattr(host, "_sidebar_collapsed", False))
    host._sidebar_collapsed = collapsed
    try:
        if collapsed:
            sidebar.pack_forget()
        else:
            target = getattr(host, "content_area", None)
            if target is not None and target.winfo_manager():
                sidebar.pack(side="left", fill="y", before=target)
            else:
                sidebar.pack(side="left", fill="y")
    except tk.TclError:
        pass
    btn_toggle = getattr(host, "btn_toggle_sidebar", None)
    if btn_toggle is not None:
        try:
            btn_toggle.configure(text="▶" if collapsed else "◀")
        except tk.TclError:
            pass
    scroller = getattr(host, "page_scroller", None)
    if scroller is not None and hasattr(scroller, "_schedule_sync"):
        scroller._schedule_sync()
    if hasattr(host, "status_var"):
        host.status_var.set(
            "Menu latéral replié." if collapsed else "Menu latéral affiché."
        )


def build_header_zoom_controls(host: Any, header: tk.Frame) -> None:
    """Construit les boutons de zoom texte A- / 100 % / A+."""
    zoom_bar = tk.Frame(header, bg=UI_COLORS["card"])
    zoom_bar.pack(side="right", padx=(8, 0))
    init_pct: str = f"{int(round(_dak_theme.UI_FONT_SCALE * 100))} %"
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


def _build_sidebar_footer(host: Any) -> None:
    """Construit les boutons utilitaires au bas du menu latéral."""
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


def build_sidebar_shell(host: Any, root_shell: tk.Frame) -> None:
    """Construit la barre latérale fixe et ses boutons utilitaires."""
    init_w: int = compute_sidebar_width(_dak_theme.UI_FONT_SCALE)
    host.sidebar = tk.Frame(root_shell, bg=UI_COLORS["sidebar"], width=init_w)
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
        wraplength=max(160, init_w - 30),
        justify="left",
    )
    lbl_ws.pack(anchor="w", pady=(3, 0))
    register_scalable_font(lbl_ws, "Segoe UI", 8, "bold")
    host.sidebar_ws_label = lbl_ws
    _build_sidebar_footer(host)
    host.sidebar_nav_frame = tk.Frame(host.sidebar, bg=UI_COLORS["sidebar"])
    host.sidebar_nav_frame.pack(fill="both", expand=True, pady=(2, 4))


def _build_header_titles(host: Any, header: tk.Frame) -> None:
    """Construit le titre et le sous-titre adaptatifs dans l'en-tête."""
    hdr_titles = tk.Frame(header, bg=UI_COLORS["card"])
    hdr_titles.pack(side="left", fill="x", expand=True)
    host.header_title_var = tk.StringVar(value="")
    lbl_ht = tk.Label(
        hdr_titles,
        textvariable=host.header_title_var,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["text"],
        font=("Segoe UI", scaled_size(14), "bold"),
        anchor="w",
        justify="left",
    )
    lbl_ht.pack(fill="x", anchor="w")
    register_scalable_font(lbl_ht, "Segoe UI", 14, "bold")
    host.header_sub_var = tk.StringVar(value="")
    lbl_hs = tk.Label(
        hdr_titles,
        textvariable=host.header_sub_var,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["muted"],
        font=("Segoe UI", scaled_size(9)),
        anchor="w",
        justify="left",
    )
    lbl_hs.pack(fill="x", anchor="w", pady=(2, 0))
    register_scalable_font(lbl_hs, "Segoe UI", 9, "normal")


def build_app_shell(host: Any) -> None:
    """Construit la barre latérale fixe et la zone de contenu principale."""
    host._sidebar_collapsed = False
    root_shell = tk.Frame(host, bg=UI_COLORS["bg"])
    root_shell.pack(fill="both", expand=True)
    build_sidebar_shell(host, root_shell)
    content_area = tk.Frame(root_shell, bg=UI_COLORS["bg"])
    content_area.pack(side="left", fill="both", expand=True)
    host.content_area = content_area
    header = tk.Frame(
        content_area,
        bg=UI_COLORS["card"],
        padx=14,
        pady=8,
        highlightbackground=UI_COLORS["border"],
        highlightthickness=1,
    )
    header.pack(fill="x")
    host.header_frame = header
    host.btn_toggle_sidebar = make_styled_button(
        header,
        text="◀",
        command=host._toggle_sidebar,
        variant="secondary",
        tooltip="Replier le menu latéral gauche",
    )
    host.btn_toggle_sidebar.configure(width=32)
    if hasattr(host.btn_toggle_sidebar, "_base_width"):
        host.btn_toggle_sidebar._base_width = 32
    host.btn_toggle_sidebar.pack(side="left", padx=(0, 10))
    build_header_zoom_controls(host, header)
    _build_header_titles(host, header)
    host._build_status_bars_and_pages(content_area)
