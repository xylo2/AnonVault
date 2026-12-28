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
    """Met à jour le champ d'édition et les choix probables de la ligne active."""
    sel = tree.selection()
    if not sel:
        return
    idx_s: str = next(iter(sel))
    if not (idx_s.isdigit() and 0 <= int(idx_s) < len(proposals)):
        return
    item = proposals[int(idx_s)]
    edit_val_var.set(str(item.get("proposed") or ""))
    alts: List[str] = [str(a) for a in item.get("alternatives", []) if str(a).strip()]
    if combo_alts is not None:
        hdr: str = (
            f"Choix probables ({len(alts)})..." if alts else "Aucun choix probable"
        )
        combo_alts.configure(values=[hdr] + alts if alts else [hdr])
        alt_var.set(hdr)
