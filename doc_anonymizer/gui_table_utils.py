# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Utilitaires partagés de pagination, recherche et régulation UI des tableaux."""

import math
import time
import tkinter as tk
from typing import Any, Callable, Dict, List, Tuple


def bind_responsive_wraplength(
    container: tk.Misc,
    label: tk.Label,
    padding: int = 56,
    min_width: int = 320,
    min_container_width: int = 120,
    add: str = "",
) -> None:
    """Ajuste wraplength sur changement réel de largeur (anti-boucle X11)."""
    state: List[int] = [0, 0, 0]

    def _on_cfg(event: Any) -> None:
        """Met à jour wraplength lors d'un redimensionnement significatif."""
        width: int = int(getattr(event, "width", 0) or 0)
        if width <= min_container_width or abs(width - state[0]) < 8:
            return
        state[0] = width
        if state[2] >= 6:
            return
        target_w: int = max(min_width, width - padding)
        if abs(target_w - state[1]) >= 8:
            state[1] = target_w
            state[2] += 1
            label.configure(wraplength=target_w)

    if add:
        container.bind("<Configure>", _on_cfg, add=add)
    else:
        container.bind("<Configure>", _on_cfg)


def matches_search_query(query: str, *fields: str) -> bool:
    """Retourne True si tous les mots de la requête apparaissent."""
    if not query:
        return True
    haystack: str = " ".join(f for f in fields if f).lower()
    return all(tok in haystack for tok in query.split())


def scroll_tree_to_top(tree: Any) -> None:
    """Remonte l'ascenseur vertical d'un Treeview tout en haut."""
    if tree is not None and hasattr(tree, "yview_moveto"):
        try:
            tree.yview_moveto(0.0)
        except tk.TclError:
            pass


def paginate_filtered_rows(
    host: Any,
    filtered: List[Tuple[int, Dict[str, Any]]],
    page_size: int,
    attrs: Tuple[str, str, str, str],
) -> List[Tuple[int, Dict[str, Any]]]:
    """Découpe une liste filtrée en pages et met à jour les boutons de page."""
    page_attr, info_var_attr, prev_btn_attr, next_btn_attr = attrs
    total_items: int = len(filtered)
    total_pages: int = max(1, math.ceil(total_items / page_size))
    cur_page: int = min(max(0, getattr(host, page_attr, 0)), total_pages - 1)
    setattr(host, page_attr, cur_page)
    start: int = cur_page * page_size
    if hasattr(host, info_var_attr):
        getattr(host, info_var_attr).set(
            f"Page {cur_page + 1} / {total_pages} ({total_items} élément(s))"
        )
    prev_state: str = "normal" if cur_page > 0 else "disabled"
    next_state: str = "normal" if (cur_page + 1) < total_pages else "disabled"
    if hasattr(host, prev_btn_attr):
        getattr(host, prev_btn_attr).configure(state=prev_state)
    if hasattr(host, next_btn_attr):
        getattr(host, next_btn_attr).configure(state=next_state)
    return filtered[start : start + page_size]


def make_throttled_ui_progress(
    host: Any, render_fn: Callable[[str, int, int], None], min_interval_s: float = 0.15
) -> Callable[[str, int, int], None]:
    """Régule les notifications de progression pour ne jamais saturer Tkinter."""
    state: Dict[str, float] = {"last": 0.0}

    def _on_prog(msg: str, cur: int = 0, tot: int = 0) -> None:
        """Relaye l'avancement au plus toutes les 150 ms sur le thread UI."""
        if getattr(host, "_closing", False) or not hasattr(host, "after"):
            return
        now: float = time.monotonic()
        is_edge: bool = tot > 0 and (cur <= 1 or cur >= tot)
        if not is_edge and (now - state["last"]) < min_interval_s:
            return
        state["last"] = now
        try:
            host.after(0, lambda m=msg, c=cur, t=tot: render_fn(m, c, t))
        except (RuntimeError, tk.TclError):
            pass

    return _on_prog
