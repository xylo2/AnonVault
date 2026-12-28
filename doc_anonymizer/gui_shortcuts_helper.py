# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Raccourcis clavier globaux et navigation rapide entre les étapes."""

import tkinter as tk
from typing import Any, List


def bind_global_window_shortcuts(host: Any) -> None:
    """Associe les raccourcis clavier globaux à la fenêtre principale."""
    host.protocol("WM_DELETE_WINDOW", host._on_close_requested)
    host.bind("<FocusIn>", host._on_window_focus_in)
    host.bind_all("<Control-f>", host._focus_contact_search)
    host.bind_all("<Control-F>", host._focus_contact_search)
    host.bind_all("<Control-plus>", lambda _e: host._adjust_font_scale(0.1))
    host.bind_all("<Control-equal>", lambda _e: host._adjust_font_scale(0.1))
    host.bind_all("<Control-minus>", lambda _e: host._adjust_font_scale(-0.1))
    host.bind_all("<Control-0>", lambda _e: host._reset_font_scale())
    host.bind_all("<Escape>", host._clear_active_search)
    host.bind_all("<Alt-Left>", lambda _e: host._step_page(-1))
    host.bind_all("<Alt-Right>", lambda _e: host._step_page(1))


def clear_active_page_search(host: Any) -> None:
    """Efface le champ de recherche actif lors de l'appui sur Échap."""
    mapping = {
        "setup": ("ent_contact_search", host._on_contact_search_typed),
        "sms": ("ent_sms_search", host._on_sms_search_typed),
        "chats": ("ent_chat_search", host._on_chat_search_typed),
    }
    pair = mapping.get(host.active_page_key)
    if pair and hasattr(host, next(iter(pair))):
        ent_name, refresh_cb = pair
        getattr(host, ent_name).delete(0, "end")
        refresh_cb()


def step_workflow_page(host: Any, delta: int) -> None:
    """Navigue vers l'étape précédente ou suivante via Alt+Flèches."""
    ini_p: str = host.current_ini_var.get()
    if not ini_p:
        return
    if host.active_page_key == "documents" and delta > 0:
        host._advance_from_documents()
        return
    if host.active_page_key == "duplicates":
        host._show_page("setup" if delta > 0 else "documents")
        return
    if host.active_page_key == "setup" and delta < 0:
        host._go_back_from_setup()
        return
    order: List[str] = list(host.nav_buttons.keys())
    if host.active_page_key in order:
        idx: int = order.index(host.active_page_key) + delta
        if 0 <= idx < len(order):
            host._show_page(order[idx])


def focus_active_page_search(host: Any) -> str:
    """Place le curseur dans la barre de recherche de l'écran actif."""
    targets = {
        "setup": "ent_contact_search",
        "sms": "ent_sms_search",
        "chats": "ent_chat_search",
    }
    attr: str = targets.get(host.active_page_key, "")
    if attr and hasattr(host, attr):
        getattr(host, attr).focus_set()
    return "break"


def maximize_window_once(host: Any) -> None:
    """Passe la fenêtre principale en mode maximisé une seule fois au démarrage."""
    if host._closing or getattr(host, "_maximized_once", False):
        return
    host._maximized_once = True
    for fn in (
        lambda: host.wm_state("zoomed"),
        lambda: host.wm_attributes("-zoomed", True),
    ):
        try:
            fn()
            return
        except tk.TclError:
            pass
    try:
        screen_w: int = max(960, int(host.winfo_screenwidth()))
        screen_h: int = max(660, int(host.winfo_screenheight()))
        host.geometry(f"{screen_w}x{screen_h}+0+0")
    except tk.TclError:
        pass
