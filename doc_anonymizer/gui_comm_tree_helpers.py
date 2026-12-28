# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Helpers de tri, filtrage et rendu Treeview pour SMS (Étape 3) et Chats (Étape 4)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Tuple


def format_chat_participants(item: Dict[str, Any]) -> str:
    """Formate proprement la liste des participants d'une conversation."""
    if item.get("participants_display"):
        return str(item["participants_display"])
    parts = item.get("participants", [])
    return (
        ", ".join(str(p) for p in parts)
        if isinstance(parts, list)
        else str(parts or "")
    )


def chat_sort_key(item: Dict[str, Any], sort_c: str) -> Tuple[Any, ...]:
    """Calcule la clé de tri d'une ligne de conversation."""
    plat_low: str = str(item.get("platform") or "").lower()
    conv_low: str = str(item.get("conversation") or "").lower()
    part_low: str = format_chat_participants(item).lower()
    cnt: int = int(item.get("count", 0))
    if sort_c == "keep":
        return (0 if item.get("selected") else 1, -cnt, conv_low)
    if sort_c == "platform":
        return (plat_low, conv_low, -cnt)
    if sort_c == "conversation":
        return (conv_low, part_low, -cnt)
    if sort_c == "participants":
        return (part_low, conv_low, -cnt)
    return (cnt, conv_low)


def sms_sort_key(item: Dict[str, Any], sort_c: str) -> Tuple[Any, ...]:
    """Calcule la clé de tri d'une ligne SMS."""
    phone_low: str = str(item.get("phone") or "").lower()
    name_low: str = str(item.get("display_name") or "").lower()
    cnt: int = int(item.get("count", 0))
    if sort_c == "keep":
        return (0 if item.get("selected") else 1, -cnt, phone_low)
    if sort_c == "phone":
        return (phone_low, -cnt)
    if sort_c == "name":
        is_generic: bool = name_low.startswith(("[numéro court]", "correspondant sms"))
        return (is_generic, name_low, -cnt)
    return (cnt, phone_low)


def configure_comm_tree_headers(
    tree: ttk.Treeview,
    cols_lbl: Dict[str, str],
    cur_col: str,
    cur_rev: bool,
    on_sort: Callable[[str], None],
) -> None:
    """Réinitialise les lignes, applique les tags et configure les en-têtes triables."""
    for iid in tree.get_children():
        tree.delete(iid)
    tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
    tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
    for col_id, base_lbl in cols_lbl.items():
        arrow: str = (" ▼" if cur_rev else " ▲") if cur_col == col_id else ""
        tree.heading(
            col_id,
            text=f"{base_lbl}{arrow}",
            command=lambda c=col_id: on_sort(c),
        )


def get_tree_yview_top(tree: ttk.Treeview, reset_scroll: bool) -> float:
    """Lit la position verticale courante d'un Treeview avant rafraîchissement."""
    if reset_scroll or not hasattr(tree, "yview"):
        return 0.0
    try:
        y_pos = tree.yview()
        return float(next(iter(y_pos))) if y_pos else 0.0
    except (tk.TclError, ValueError, TypeError):
        return 0.0


def restore_tree_scroll(
    tree: ttk.Treeview,
    saved_y: float,
    reset_scroll: bool,
    scroll_top_fn: Callable[[ttk.Treeview], None],
) -> None:
    """Remonte en haut ou restaure la position verticale d'un Treeview."""
    if reset_scroll:
        scroll_top_fn(tree)
    elif saved_y > 0.0 and hasattr(tree, "yview_moveto"):
        try:
            tree.yview_moveto(saved_y)
        except tk.TclError:
            pass
