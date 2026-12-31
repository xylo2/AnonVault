# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction visuelle et mise à jour de l'encadré d'avancement (Étape 6)."""

import time
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List, Tuple
from desktop_app_kit import register_scalable_font, scaled_size
from doc_anonymizer.gui_loading_banner import (
    BANNER_MIN_REFRESH_INTERVAL,
    MAX_WORKER_SLOTS,
)
from doc_anonymizer.gui_table_utils import bind_responsive_wraplength

PROGRESS_STATE_PALETTE: Dict[str, Tuple[str, str, str, str]] = {
    "idle": ("#f8fafc", "#cbd5e1", "#e2e8f0", "#334155"),
    "running": ("#eff6ff", "#60a5fa", "#1d4ed8", "#ffffff"),
    "done": ("#ecfdf5", "#34d399", "#047857", "#ffffff"),
}


def update_run_worker_slots(host: Any, slots: Dict[int, str]) -> None:
    """Met à jour les emplacements fixes en ordre croissant (Thread 1 -> 4)."""
    slot_vars: List[tk.StringVar] = getattr(host, "run_worker_slot_vars", [])
    slot_labels: List[tk.Label] = getattr(host, "run_worker_slot_labels", [])
    if not slot_vars or not slot_labels:
        return
    now: float = time.monotonic()
    last_ts: float = float(getattr(host, "_last_run_slots_refresh", 0.0))
    has_active: bool = any(bool(v) for v in slots.values())
    if has_active and (now - last_ts) < BANNER_MIN_REFRESH_INTERVAL:
        return
    setattr(host, "_last_run_slots_refresh", now)
    for idx in range(min(MAX_WORKER_SLOTS, len(slot_vars))):
        s_var = slot_vars[idx]
        lbl = slot_labels[idx]
        text_val: str = str(slots.get(idx, "") or "")
        if text_val:
            if s_var.get() != text_val:
                s_var.set(text_val)
            if not lbl.winfo_ismapped():
                lbl.pack(anchor="w", fill="x")
        elif lbl.winfo_ismapped():
            s_var.set("")
            lbl.pack_forget()


def _sync_progress_box_colors(box: tk.Frame, lbl_badge: tk.Label, state: str) -> None:
    """Applique la palette de couleur au bandeau et à ses enfants."""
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


def update_run_progress_visual(
    host: Any, badge: str, detail: str, pct: int, state: str = "running"
) -> None:
    """Met à jour le bandeau d'avancement et le replie intégralement à la fin."""
    if (lbl_var := getattr(host, "run_progress_label_var", None)) is not None:
        lbl_var.set(detail)
    if (badge_var := getattr(host, "run_phase_badge_var", None)) is not None:
        badge_var.set(badge)
    if (pct_var := getattr(host, "run_pct_var", None)) is not None:
        pct_var.set(f"{max(0, min(100, int(pct)))} %")
    box = getattr(host, "run_progress_box", None)
    lbl_badge = getattr(host, "lbl_run_phase_badge", None)
    if box is None:
        return
    if state == "running":
        if not box.winfo_ismapped():
            anchor = getattr(host, "run_progress_anchor", None)
            if anchor is not None and anchor.winfo_ismapped():
                box.pack(fill="x", pady=(2, 10), before=anchor)
            else:
                box.pack(fill="x", pady=(2, 10))
        if lbl_badge is not None:
            _sync_progress_box_colors(box, lbl_badge, state)
    else:
        update_run_worker_slots(host, {})
        if box.winfo_ismapped():
            box.pack_forget()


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
    """Construit un bandeau d'avancement unifié masqué tant qu'inactif."""
    box = tk.Frame(
        card,
        bg="#f8fafc",
        highlightbackground="#cbd5e1",
        highlightthickness=1,
        padx=12,
        pady=10,
    )
    host.run_progress_box = box
    _build_progress_header_row(host, box)
    bind_responsive_wraplength(
        box, host.lbl_run_progress, padding=175, min_width=240, add="+"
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
    slots_frame = tk.Frame(box, bg="#f8fafc")
    slots_frame.pack(fill="x", pady=(6, 0))
    host.run_worker_slot_vars = []
    host.run_worker_slot_labels = []
    for _ in range(MAX_WORKER_SLOTS):
        s_var = tk.StringVar(value="")
        lbl_s = tk.Label(
            slots_frame,
            textvariable=s_var,
            bg="#f8fafc",
            fg="#334155",
            font=("Consolas", scaled_size(8)),
            anchor="w",
            justify="left",
        )
        register_scalable_font(lbl_s, "Consolas", 8, "normal")
        host.run_worker_slot_vars.append(s_var)
        host.run_worker_slot_labels.append(lbl_s)
