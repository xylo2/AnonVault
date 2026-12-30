# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Bandeau visuel unifié avec barre monotone et emplacements par thread."""

import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Optional, Tuple
from doc_anonymizer.gui_widgets import register_scalable_font, scaled_size

MAX_WORKER_SLOTS: int = 4


def _refresh_ancestor_scroll_canvas(widget: tk.Misc) -> None:
    """Recalcule la scrollregion du Canvas parent après changement de hauteur."""
    cur: Optional[tk.Misc] = widget.master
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


def _attach_worker_slots(box: tk.Frame) -> List[tk.StringVar]:
    """Crée les emplacements fixes par thread actif dans le bandeau."""
    slots_frame = tk.Frame(box, bg="#eff6ff")
    slots_frame.pack(fill="x", pady=(4, 0))
    slot_vars: List[tk.StringVar] = list()
    slot_labels: List[tk.Label] = list()
    for _ in range(MAX_WORKER_SLOTS):
        s_var = tk.StringVar(value="")
        lbl_s = tk.Label(
            slots_frame,
            textvariable=s_var,
            bg="#eff6ff",
            fg="#334155",
            font=("Consolas", scaled_size(8)),
            anchor="w",
            justify="left",
        )
        register_scalable_font(lbl_s, "Consolas", 8, "normal")
        slot_vars.append(s_var)
        slot_labels.append(lbl_s)
    setattr(box, "_worker_slot_vars", slot_vars)
    setattr(box, "_worker_slot_labels", slot_labels)
    setattr(box, "_slots_frame", slots_frame)
    return slot_vars


def create_loading_banner(
    parent: tk.Frame, initial_text: str = "Chargement en cours..."
) -> Tuple[tk.Frame, tk.StringVar, ttk.Progressbar]:
    """Crée un bandeau unifié avec barre monotone et emplacements par thread."""
    box = tk.Frame(
        parent,
        bg="#eff6ff",
        highlightbackground="#93c5fd",
        highlightthickness=1,
        padx=10,
        pady=6,
    )
    top_row = tk.Frame(box, bg="#eff6ff")
    top_row.pack(fill="x")
    msg_var = tk.StringVar(value=initial_text)
    lbl = tk.Label(
        top_row,
        textvariable=msg_var,
        bg="#eff6ff",
        fg="#1e40af",
        font=("Segoe UI", scaled_size(9), "bold"),
        anchor="w",
        justify="left",
    )
    lbl.pack(side="left", fill="x", expand=True, padx=(0, 12))
    register_scalable_font(lbl, "Segoe UI", 9, "bold")
    pbar = ttk.Progressbar(top_row, mode="indeterminate", length=200)
    pbar.pack(side="right")
    _attach_worker_slots(box)
    setattr(box, "_max_ratio", 0.0)
    return box, msg_var, pbar


def update_banner_worker_slots(box: tk.Frame, slots: Dict[int, str]) -> None:
    """Met à jour les emplacements fixes par thread actif sans clignotement."""
    slot_vars: List[tk.StringVar] = getattr(box, "_worker_slot_vars", list())
    slot_labels: List[tk.Label] = getattr(box, "_worker_slot_labels", list())
    if not slot_vars or not slot_labels:
        return
    for idx, (s_var, lbl) in enumerate(zip(slot_vars, slot_labels)):
        text_val: str = slots.get(idx, "")
        if text_val:
            if s_var.get() != text_val:
                s_var.set(text_val)
            if not lbl.winfo_ismapped():
                lbl.pack(anchor="w", fill="x")
        else:
            if s_var.get():
                s_var.set("")
            if lbl.winfo_ismapped():
                lbl.pack_forget()


def _apply_monotonic_progress(
    box: tk.Frame,
    pbar: ttk.Progressbar,
    progress: Optional[Tuple[int, int]],
) -> None:
    """Fait avancer la barre sans jamais la faire reculer."""
    if progress is not None and progress[1] > 0:
        raw_ratio: float = min(1.0, max(0.0, progress[0] / float(progress[1])))
        prev_ratio: float = float(getattr(box, "_max_ratio", 0.0))
        ratio: float = max(prev_ratio, raw_ratio)
        setattr(box, "_max_ratio", ratio)
        pbar.stop()
        pbar.configure(mode="determinate", maximum=1000, value=int(round(ratio * 1000)))
    elif float(getattr(box, "_max_ratio", 0.0)) <= 0.0:
        if str(pbar.cget("mode")) != "indeterminate":
            pbar.configure(mode="indeterminate")
        pbar.start(12)


def set_loading_banner_state(
    box: tk.Frame,
    msg_var: tk.StringVar,
    pbar: ttk.Progressbar,
    active: bool,
    message: str = "",
    before_widget: Optional[tk.Misc] = None,
    progress: Optional[Tuple[int, int]] = None,
    worker_slots: Optional[Dict[int, str]] = None,
) -> None:
    """Affiche ou masque le bandeau unifié avec barre croissante et slots."""
    if not active:
        setattr(box, "_max_ratio", 0.0)
        update_banner_worker_slots(box, dict())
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
    if worker_slots is not None:
        update_banner_worker_slots(box, worker_slots)
    if not box.winfo_ismapped():
        if before_widget is not None and before_widget.winfo_ismapped():
            box.pack(fill="x", pady=(0, 6), before=before_widget)
        else:
            box.pack(fill="x", pady=(0, 6))
        _refresh_ancestor_scroll_canvas(box)
    try:
        _apply_monotonic_progress(box, pbar, progress)
    except tk.TclError:
        pass
