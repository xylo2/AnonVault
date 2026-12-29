# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Bandeau visuel avec barre de progression animée pour les chargements longs."""

import tkinter as tk
from tkinter import ttk
from typing import Tuple
from doc_anonymizer.gui_widgets import register_scalable_font, scaled_size


def _refresh_ancestor_scroll_canvas(widget: tk.Misc) -> None:
    """Recalcule la scrollregion du Canvas parent après changement de hauteur."""
    cur: tk.Misc | None = widget.master
    while cur is not None:
        if isinstance(cur, tk.Canvas):
            try:
                cur.update_idletasks()
                bbox = cur.bbox("all")
                if bbox is not None:
                    cur.configure(scrollregion=bbox)
                cur.yview_moveto(0.0)
            except tk.TclError:
                pass
            return
        cur = getattr(cur, "master", None)


def create_loading_banner(
    parent: tk.Frame, initial_text: str = "Chargement en cours..."
) -> Tuple[tk.Frame, tk.StringVar, ttk.Progressbar]:
    """Crée un bandeau masquable avec barre animée et texte d'avancement."""
    box = tk.Frame(
        parent,
        bg="#eff6ff",
        highlightbackground="#93c5fd",
        highlightthickness=1,
        padx=10,
        pady=6,
    )
    msg_var = tk.StringVar(value=initial_text)
    lbl = tk.Label(
        box,
        textvariable=msg_var,
        bg="#eff6ff",
        fg="#1e40af",
        font=("Segoe UI", scaled_size(9), "bold"),
        anchor="w",
        justify="left",
    )
    lbl.pack(side="left", fill="x", expand=True, padx=(0, 12))
    register_scalable_font(lbl, "Segoe UI", 9, "bold")
    pbar = ttk.Progressbar(box, mode="indeterminate", length=200)
    pbar.pack(side="right")
    return box, msg_var, pbar


def set_loading_banner_state(
    box: tk.Frame,
    msg_var: tk.StringVar,
    pbar: ttk.Progressbar,
    active: bool,
    message: str = "",
    before_widget: tk.Misc | None = None,
    progress: Tuple[int, int] | None = None,
) -> None:
    """Affiche ou masque le bandeau et pilote la barre (indéterminée ou %)."""
    if not active:
        try:
            pbar.stop()
        except tk.TclError:
            pass
        if box.winfo_ismapped():
            box.pack_forget()
            _refresh_ancestor_scroll_canvas(box)
        return
    if message:
        msg_var.set(message)
    was_mapped: bool = bool(box.winfo_ismapped())
    if not was_mapped:
        if before_widget is not None and before_widget.winfo_ismapped():
            box.pack(fill="x", pady=(0, 6), before=before_widget)
        else:
            box.pack(fill="x", pady=(0, 6))
        _refresh_ancestor_scroll_canvas(box)
    try:
        if progress is not None and progress[1] > 0:
            pbar.stop()
            pbar.configure(mode="determinate", maximum=progress[1], value=progress[0])
        else:
            if str(pbar.cget("mode")) != "indeterminate":
                pbar.configure(mode="indeterminate")
            pbar.start(12)
    except tk.TclError:
        pass
