# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Helpers d'affichage et d'édition du tableau de désanonymisation (Étape 9)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List


def render_deanon_treeview(tree: ttk.Treeview, proposals: List[Dict[str, Any]]) -> None:
    """Remplit le Treeview de désanonymisation avec coloration statut."""
    for iid in tree.get_children():
        tree.delete(iid)
    for idx, item in enumerate(proposals):
        is_on: bool = bool(item.get("apply")) and bool(
            str(item.get("proposed") or "").strip()
        )
        tree.insert(
            "",
            "end",
            iid=str(idx),
            values=(
                "✓ Oui" if is_on else "✕ Non",
                item.get("token", ""),
                item.get("proposed", ""),
                item.get("status", ""),
                item.get("count", 1),
                item.get("context", ""),
            ),
            tags=("kept" if is_on else "ignored",),
        )


def sync_deanon_row_selection(
    tree: ttk.Treeview,
    proposals: List[Dict[str, Any]],
    edit_val_var: tk.StringVar,
    alt_var: tk.StringVar,
    combo_alts: Any,
) -> None:
    """Met à jour le champ d'édition et affiche la liste déroulante si ambigu."""
    sel = tree.selection()
    if not sel:
        return
    idx_s: str = next(iter(sel))
    if not (idx_s.isdigit() and 0 <= int(idx_s) < len(proposals)):
        return
    item = proposals[int(idx_s)]
    proposed_val: str = str(item.get("proposed") or "").strip()
    edit_val_var.set(proposed_val)
    alts: List[str] = [
        str(a)
        for a in item.get("alternatives", [])
        if str(a).strip() and str(a).strip().lower() != proposed_val.lower()
    ]
    if combo_alts is not None:
        if alts:
            hdr: str = f"Choix probables ({len(alts)})..."
            combo_alts.configure(values=[hdr] + alts)
            alt_var.set(hdr)
            if not combo_alts.winfo_ismapped():
                combo_alts.pack(
                    side="left",
                    padx=(0, 8),
                    before=getattr(combo_alts, "_pack_before_widget", None),
                )
        else:
            alt_var.set("Correspondance unique")
            if combo_alts.winfo_ismapped():
                combo_alts.pack_forget()
