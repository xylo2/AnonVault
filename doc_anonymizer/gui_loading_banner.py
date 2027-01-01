# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Bandeau visuel unifié avec barre monotone et emplacements par thread."""

import time
import tkinter as tk
from tkinter import ttk
from typing import Dict, List, Optional, Tuple
from desktop_app_kit import register_scalable_font, scaled_size

MAX_WORKER_SLOTS: int = 4
BANNER_MIN_REFRESH_INTERVAL: float = 0.5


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
    pbar = ttk.Progressbar(
        top_row, mode="determinate", maximum=1000, value=0, length=200
    )
    pbar.pack(side="right")
    _attach_worker_slots(box)
    setattr(box, "_max_ratio", 0.0)
    setattr(box, "_last_ui_refresh", 0.0)
    return box, msg_var, pbar


def update_banner_worker_slots(box: tk.Frame, slots: Dict[int, str]) -> None:
    """Met à jour les emplacements fixes en ordre croissant (Thread 1 -> 4)."""
    slot_vars: List[tk.StringVar] = getattr(box, "_worker_slot_vars", list())
    slot_labels: List[tk.Label] = getattr(box, "_worker_slot_labels", list())
    if not slot_vars or not slot_labels:
        return
    for idx in range(min(MAX_WORKER_SLOTS, len(slot_vars))):
        s_var = slot_vars[idx]
        lbl = slot_labels[idx]
        text_val: str = str(slots.get(idx, "") or "")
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
    """Fait avancer la barre déterminée sans jamais la faire reculer."""
    if progress is not None and progress[1] > 0:
        cur_v, tot_v = progress
        raw_ratio: float = min(1.0, max(0.0, cur_v / float(tot_v)))
        prev_ratio: float = float(getattr(box, "_max_ratio", 0.0))
        ratio: float = max(prev_ratio, raw_ratio)
        setattr(box, "_max_ratio", ratio)
        pbar.stop()
        pbar.configure(mode="determinate", maximum=1000, value=int(round(ratio * 1000)))
    elif float(getattr(box, "_max_ratio", 0.0)) <= 0.0:
        pbar.stop()
        pbar.configure(mode="determinate", maximum=1000, value=0)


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
    """Affiche ou replie intégralement le bandeau unifié dans son conteneur."""
    if not active:
        setattr(box, "_max_ratio", 0.0)
        setattr(box, "_last_ui_refresh", 0.0)
        update_banner_worker_slots(box, dict())
        try:
            pbar.stop()
        except tk.TclError:
            pass
        if box.winfo_ismapped():
            box.pack_forget()
        return
    now: float = time.monotonic()
    last_ts: float = float(getattr(box, "_last_ui_refresh", 0.0))
    is_mapped: bool = bool(box.winfo_ismapped())
    is_final: bool = (
        progress is not None and progress[1] > 0 and progress[0] >= progress[1]
    ) or message.startswith("Finalisation")
    if is_mapped and not is_final and (now - last_ts) < BANNER_MIN_REFRESH_INTERVAL:
        return
    setattr(box, "_last_ui_refresh", now)
    if message:
        msg_var.set(message)
    if worker_slots is not None:
        update_banner_worker_slots(box, worker_slots)
    if not is_mapped:
        if before_widget is not None and before_widget.winfo_ismapped():
            box.pack(fill="x", padx=16, pady=(4, 2), before=before_widget)
        else:
            box.pack(fill="x", padx=16, pady=(4, 2))
    try:
        _apply_monotonic_progress(box, pbar, progress)
    except tk.TclError:
        pass
