# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction visuelle et mise à jour de l'encadré d'avancement (Étape 6)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, Tuple
from doc_anonymizer.gui_widgets import register_scalable_font, scaled_size

PROGRESS_STATE_PALETTE: Dict[str, Tuple[str, str, str, str]] = {
    "idle": ("#f8fafc", "#cbd5e1", "#e2e8f0", "#334155"),
    "running": ("#eff6ff", "#60a5fa", "#1d4ed8", "#ffffff"),
    "done": ("#ecfdf5", "#34d399", "#047857", "#ffffff"),
}


def update_run_progress_visual(
    host: Any, badge: str, detail: str, pct: int, state: str = "running"
) -> None:
    """Met à jour le bandeau d'avancement contrasté de l'Étape 6."""
    if (lbl_var := getattr(host, "run_progress_label_var", None)) is not None:
        lbl_var.set(detail)
    if (badge_var := getattr(host, "run_phase_badge_var", None)) is not None:
        badge_var.set(badge)
    if (pct_var := getattr(host, "run_pct_var", None)) is not None:
        pct_var.set(f"{max(0, min(100, int(pct)))} %")
    box = getattr(host, "run_progress_box", None)
    lbl_badge = getattr(host, "lbl_run_phase_badge", None)
    if box is not None and lbl_badge is not None:
        bg_c, bd_c, tag_bg, tag_fg = PROGRESS_STATE_PALETTE.get(
            state, PROGRESS_STATE_PALETTE["idle"]
        )
        try:
            box.configure(bg=bg_c, highlightbackground=bd_c)
            lbl_badge.configure(bg=tag_bg, fg=tag_fg)
            for child in box.winfo_children():
                if child is not lbl_badge and isinstance(child, (tk.Frame, tk.Label)):
                    child.configure(bg=bg_c)
                    for sub in child.winfo_children():
                        if sub is not lbl_badge and isinstance(sub, tk.Label):
                            sub.configure(bg=bg_c)
        except tk.TclError:
            pass


def _build_progress_header_row(host: Any, box: tk.Frame) -> None:
    """Construit la ligne d'en-tête (badge phase, détail et pourcentage)."""
    top_row = tk.Frame(box, bg="#f8fafc")
    top_row.pack(fill="x", pady=(0, 6))
    host.run_phase_badge_var = tk.StringVar(value="PRÊT")
    lbl_badge = tk.Label(
        top_row,
        textvariable=host.run_phase_badge_var,
        bg="#e2e8f0",
        fg="#334155",
        font=("Segoe UI", scaled_size(9), "bold"),
        padx=10,
        pady=2,
    )
    lbl_badge.pack(side="left", padx=(0, 10))
    host.lbl_run_phase_badge = lbl_badge
    register_scalable_font(lbl_badge, "Segoe UI", 9, "bold")
    host.run_pct_var = tk.StringVar(value="0 %")
    lbl_pct = tk.Label(
        top_row,
        textvariable=host.run_pct_var,
        bg="#f8fafc",
        fg="#1e3a8a",
        font=("Segoe UI", scaled_size(12), "bold"),
    )
    lbl_pct.pack(side="right")
    register_scalable_font(lbl_pct, "Segoe UI", 12, "bold")
    host.run_progress_label_var = tk.StringVar(value="Prêt à démarrer (0 %).")
    lbl_detail = tk.Label(
        top_row,
        textvariable=host.run_progress_label_var,
        bg="#f8fafc",
        fg="#0f172a",
        font=("Segoe UI", scaled_size(10), "bold"),
        anchor="w",
        justify="left",
        wraplength=560,
    )
    lbl_detail.pack(side="left", fill="x", expand=True)
    host.lbl_run_progress = lbl_detail
    register_scalable_font(lbl_detail, "Segoe UI", 10, "bold")


def build_run_progress_panel(host: Any, card: tk.Frame) -> None:
    """Construit un bandeau d'avancement très lisible avec badge et pourcentage."""
    box = tk.Frame(
        card,
        bg="#f8fafc",
        highlightbackground="#cbd5e1",
        highlightthickness=1,
        padx=12,
        pady=10,
    )
    box.pack(fill="x", pady=(2, 10))
    host.run_progress_box = box
    _build_progress_header_row(host, box)
    lbl_detail = host.lbl_run_progress
    box.bind(
        "<Configure>",
        lambda e: (
            lbl_detail.configure(wraplength=max(240, e.width - 175))
            if getattr(e, "width", 0) > 120
            else None
        ),
        add="+",
    )
    style = ttk.Style()
    style.configure("Thick.Horizontal.TProgressbar", thickness=14)
    host.progress = ttk.Progressbar(
        box,
        mode="determinate",
        maximum=100.0,
        value=0.0,
        style="Thick.Horizontal.TProgressbar",
    )
    host.progress.pack(fill="x")
