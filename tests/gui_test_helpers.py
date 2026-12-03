# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Cycle de vie partagé des instances Tkinter pour éviter l'épuisement Tcl/GDI."""

import os
import tempfile
import tkinter as tk
from typing import Optional

os.environ.setdefault("ANONYMIZER_SCREEN_READER", "1")
import gui_anonymizer  # noqa: E402

_BOOT_DIR: str = tempfile.mkdtemp(prefix="anonvault_shared_tk_")
os.makedirs(os.path.join(_BOOT_DIR, "data"), exist_ok=True)
for _fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
    with open(os.path.join(_BOOT_DIR, "data", _fn), "w", encoding="utf-8") as _f:
        _f.write("# Data\n")

_ORIG_BOOT_ROOT: str = gui_anonymizer.ROOT_DIR
_SHARED_APP: Optional[gui_anonymizer.AnonymizerGuiApp] = None
try:
    gui_anonymizer.ROOT_DIR = _BOOT_DIR
    _SHARED_APP = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=True)
    _SHARED_APP.withdraw()
except tk.TclError:
    _SHARED_APP = None
finally:
    gui_anonymizer.ROOT_DIR = _ORIG_BOOT_ROOT


def _reset_shared_filters(app: gui_anonymizer.AnonymizerGuiApp) -> None:
    """Remet à zéro les variables de filtre des tableaux entre deux tests."""
    for var_name, default_val in (
        ("contact_filter_search_var", ""),
        ("contact_filter_view_var", "Tous"),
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


def acquire_shared_gui_app(
    tmp_root: str, sync_tasks: bool = True
) -> gui_anonymizer.AnonymizerGuiApp:
    """Initialise ou réinitialise l'instance unique AnonymizerGuiApp."""
    global _SHARED_APP
    gui_anonymizer.ROOT_DIR = tmp_root
    if _SHARED_APP is None or not _SHARED_APP.winfo_exists():
        _SHARED_APP = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=True)
        _SHARED_APP.withdraw()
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
