# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Cycle de vie partagé des instances Tkinter avec initialisation paresseuse."""

import atexit
import faulthandler
import os
import sys
import tempfile
import tkinter as tk
from typing import Optional

if os.name != "nt" and sys.__stderr__ is not None:
    faulthandler.dump_traceback_later(10, repeat=True, file=sys.__stderr__)

os.environ.setdefault("ANONYMIZER_SCREEN_READER", "1")
import gui_anonymizer  # noqa: E402
from doc_anonymizer.gui_widgets import set_screen_reader_mode  # noqa: E402

_BOOT_DIR: str = ""
_SHARED_APP: Optional[gui_anonymizer.AnonymizerGuiApp] = None


def _ensure_boot_dir() -> str:
    """Prépare le répertoire minimal de démarrage uniquement au premier besoin."""
    global _BOOT_DIR
    if _BOOT_DIR and os.path.isdir(_BOOT_DIR):
        return _BOOT_DIR
    _BOOT_DIR = tempfile.mkdtemp(prefix="anonvault_shared_tk_")
    os.makedirs(os.path.join(_BOOT_DIR, "data"), exist_ok=True)
    for fn in (
        "mots_exclus.txt",
        "prenoms.txt",
        "collisions_noms.txt",
        "villes_masquees.txt",
    ):
        with open(os.path.join(_BOOT_DIR, "data", fn), "w", encoding="utf-8") as f_d:
            f_d.write("# Data\n")
    return _BOOT_DIR


def _reset_shared_filters(app: gui_anonymizer.AnonymizerGuiApp) -> None:
    """Remet à zéro les variables de filtre, tris et listes entre deux tests."""
    app._force_async_bg = False  # type: ignore[attr-defined]
    app._contacts_loading_ini = ""  # type: ignore[attr-defined]
    app._contacts_loaded_ini = ""  # type: ignore[attr-defined]
    app._sms_loaded_ini = ""  # type: ignore[attr-defined]
    app._chats_loaded_ini = ""  # type: ignore[attr-defined]
    app.deanon_files = []
    app.deanon_proposals = []
    app.duplicate_filter_items = []
    app.contact_filter_items = []
    app.sms_filter_items = []
    app.chat_filter_items = []
    app.contact_sort_col = "alias"
    app.contact_sort_reverse = False
    app.sms_sort_col = "count"
    app.sms_sort_reverse = True
    app.chat_sort_col = "count"
    app.chat_sort_reverse = True
    for var_name, default_val in (
        ("contact_filter_search_var", ""),
        ("contact_filter_view_var", "Tous"),
        ("contact_group_var", "Tous types"),
        ("contact_domain_var", "Tous domaines"),
        ("contact_filter_domain_var", "Tous domaines"),
        ("contact_min_msg_var", "Tous"),
        ("sms_filter_search_var", ""),
        ("sms_filter_view_var", "Tous"),
        ("sms_min_msg_var", "Tous"),
        ("chat_filter_search_var", ""),
        ("chat_min_msg_var", "Tous"),
    ):
        var_obj = getattr(app, var_name, None)
        if var_obj is not None:
            var_obj.set(default_val)
def _shutdown_shared_gui_app() -> None:
    """Détruit proprement l'instance Tkinter partagée avant l'arrêt Python."""
    global _SHARED_APP
    if os.name != "nt":
        faulthandler.cancel_dump_traceback_later()
    app = _SHARED_APP
    _SHARED_APP = None
    if app is None:
        return
    try:
        app._closing = True
        if hasattr(app, "_flush_and_cancel_pending_timers"):
            app._flush_and_cancel_pending_timers()
        app.destroy()
    except tk.TclError:
        pass


atexit.register(_shutdown_shared_gui_app)


def _install_headless_x11_guards() -> None:
    """Neutralise les appels X11 bloquants sous Xvfb sans gestionnaire de fenêtres."""
    if os.name == "nt":
        return
    set_screen_reader_mode(True)
    tk.Misc.grab_set = lambda self: None  # type: ignore[method-assign]
    tk.Misc.grab_set_global = lambda self: None  # type: ignore[method-assign]
    tk.Misc.grab_release = lambda self: None  # type: ignore[method-assign]
    tk.Misc.wait_visibility = lambda self, window=None: None  # type: ignore[method-assign]


def acquire_shared_gui_app(
    tmp_root: str, sync_tasks: bool = True
) -> gui_anonymizer.AnonymizerGuiApp:
    """Initialise paresseusement ou réinitialise l'instance unique AnonymizerGuiApp."""
    global _SHARED_APP
    _install_headless_x11_guards()
    if _SHARED_APP is None or not _SHARED_APP.winfo_exists():
        boot_dir: str = _ensure_boot_dir()
        orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            gui_anonymizer.ROOT_DIR = boot_dir
            _SHARED_APP = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=True)
            _SHARED_APP._maximized_once = True
            _SHARED_APP.withdraw()
        finally:
            gui_anonymizer.ROOT_DIR = orig_root
    gui_anonymizer.ROOT_DIR = tmp_root
    release_shared_gui_app(_SHARED_APP)
    _reset_shared_filters(_SHARED_APP)
    _SHARED_APP.controller.workspaces_base_dir = tmp_root
    _SHARED_APP.controller.ws_manager.workspaces_base_dir = tmp_root
    _SHARED_APP._sync_docs_tasks = sync_tasks  # type: ignore[attr-defined]
    _SHARED_APP._last_focus_refresh_ts = float("inf")
    _SHARED_APP.is_running = False
    _SHARED_APP.current_proc = None
    _SHARED_APP._set_workflow_mode("lawyer", navigate=False)
    _SHARED_APP._refresh_gate_workspace_panel()
    _SHARED_APP._show_page("gate")
    return _SHARED_APP


def release_shared_gui_app(app: Optional[gui_anonymizer.AnonymizerGuiApp]) -> None:
    """Nettoie les fenêtres modales enfants sans détruire la racine Tcl/Tk."""
    if app is None:
        return
    try:
        app.grab_release()
        for child in list(app.winfo_children()):
            if isinstance(child, tk.Toplevel):
                child.destroy()
    except tk.TclError:
        pass
