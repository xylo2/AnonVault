# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Cycle de vie partagé des instances Tkinter et hôte headless mutualisé."""

import atexit
from contextlib import contextmanager
import faulthandler
import os
import sys
import tempfile
import tkinter as tk
from types import SimpleNamespace
from typing import Iterator, Optional
from unittest.mock import MagicMock

if os.name != "nt" and sys.__stderr__ is not None:
    faulthandler.dump_traceback_later(10, repeat=True, file=sys.__stderr__)

os.environ.setdefault("ANONYMIZER_SCREEN_READER", "1")
import gui_anonymizer  # noqa: E402
from desktop_app_kit import SCREEN_READER_MODE, set_screen_reader_mode
from doc_anonymizer.gui_audit_export_mixin import GuiAuditExportMixin
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_contact_actions_mixin import GuiContactActionsMixin
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_ingest_mixin import GuiIngestMixin
from doc_anonymizer.gui_runner_mixin import GuiRunnerMixin
from doc_anonymizer.gui_sms_actions_mixin import GuiSmsActionsMixin
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin

_BOOT_DIR: str = ""
_SHARED_APP: Optional[gui_anonymizer.AnonymizerGuiApp] = None


def _make_var(initial: object = "") -> SimpleNamespace:
    """Construit une variable réactive légère compatible .get()/.set() sans Tcl."""
    state = {"v": initial}
    return SimpleNamespace(
        get=lambda: state["v"],
        set=lambda val: state.update(v=val),
    )


_ORDERED_MIXINS = tuple(
    sorted(
        (
            GuiWindowLifecycleMixin,
            GuiAuditExportMixin,
            GuiChatTableMixin,
            GuiContactActionsMixin,
            GuiDeanonActionsMixin,
            GuiIngestMixin,
            GuiRunnerMixin,
            GuiSmsActionsMixin,
            GuiSmsTableMixin,
        ),
        key=lambda c: len(c.__mro__),
        reverse=True,
    )
)


class HeadlessMixinsHost(*_ORDERED_MIXINS):  # type: ignore[misc]
    """Hôte headless mutualisé exposant tous les mixins GUI sans fenêtre Tcl/Tk."""

    def __init__(self, ini_path: str = "", controller: object = None) -> None:
        """Initialise les attributs, variables et listes partagés par les mixins."""
        self._closing = False
        self.is_running = False
        self.current_proc = None
        self.active_page_key = "setup"
        self.workflow_mode = "ia"
        self.log_visible = False
        self._log_sanitizer = None
        self._startup_pct = 2
        self._ui_prefs_file = ""
        self._last_focus_refresh_ts = 0.0
        self.current_ini_var = _make_var(ini_path)  # type: ignore[assignment]
        self.status_var = _make_var("")  # type: ignore[assignment]
        self.run_progress_label_var = _make_var("")
        self.deanon_files_var = _make_var("")
        self.deanon_edit_val_var = _make_var("")
        self.deanon_alt_var = _make_var("")
        self.audit_alias_edit_var = _make_var("")
        self.audit_count_var = _make_var("")
        self.lawyer_filter_mode_var = _make_var("ai_list")
        self.txt_ai_pieces_list = SimpleNamespace(get=lambda *_a: "aucune.txt")
        self.nav_buttons = {
            k: None for k in ("gate", "documents", "duplicates", "setup", "sms")
        }
        self.stat_vars = {
            k: _make_var("0") for k in ("docs", "names", "coords", "ids", "locs")
        }
        for widget_attr in (
            "progress",
            "btn_main_run",
            "btn_fast_reanon",
            "btn_stop",
            "btn_after_run_next",
            "btn_review_discovered",
            "contacts_filter_tree",
            "sms_filter_tree",
            "deanon_tree",
        ):
            setattr(self, widget_attr, MagicMock())
        self.controller = controller if controller is not None else MagicMock()
        self.contact_filter_items: list[dict] = []
        self.sms_filter_items: list[dict] = []
        self.chat_filter_items: list[dict] = []
        self.deanon_files: list[str] = []
        self.deanon_proposals: list[dict] = []
        self.shown_pages: list[str] = []
    @staticmethod
    def _contact_decision(item: dict) -> str:
        """Retourne la décision courante du contact."""
        return str(item.get("decision") or "undecided")

    @staticmethod
    def _is_short_sms_item(item: dict) -> bool:
        """Retourne True si la ligne SMS correspond à un numéro court."""
        return bool(item.get("is_short"))

    @staticmethod
    def _get_sms_min_messages() -> int:
        """Retourne le seuil minimal de messages SMS."""
        return 0

    @staticmethod
    def _matches_search_query(_q: str, *_fields: str) -> bool:
        """Accepte toutes les lignes dans les tests unitaires."""
        return True

    def _iter_filtered_contacts(self) -> list:
        """Retourne tous les contacts indexés."""
        return list(enumerate(self.contact_filter_items))

    def _iter_filtered_sms(self) -> list:
        """Retourne tous les SMS indexés."""
        return list(enumerate(self.sms_filter_items))

    def _render_contact_filter_tree(self, reset_scroll: bool = False) -> None:
        """No-op rendu contacts."""

    def _persist_contact_filter_now(self) -> None:
        """No-op persistance contacts."""

    def _refresh_contact_filter_list(self) -> None:
        """No-op rechargement contacts."""

    def _render_sms_filter_tree(self, reset_scroll: bool = False) -> None:
        """No-op rendu SMS."""

    def _persist_sms_filter_now(self) -> None:
        """No-op persistance SMS."""

    def _persist_chat_filter_now(self) -> None:
        """No-op persistance chats."""

    def _refresh_audit_list(self) -> None:
        """No-op rafraîchissement audit."""

    def _schedule_debounced_save(self, _attr: str, cb: object) -> None:
        """Exécute la sauvegarde différée immédiatement."""
        if callable(cb):
            cb()

    def _show_page(self, key: str) -> None:
        """Mémorise la page active."""
        self.active_page_key = key
        self.shown_pages.append(key)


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


@contextmanager
def headless_x11_guards() -> Iterator[None]:
    """Neutralise temporairement les appels X11 bloquants sous Xvfb puis restaure."""
    if os.name == "nt":
        yield
        return
    prev_sr: bool = SCREEN_READER_MODE
    orig_grab = tk.Misc.grab_set
    orig_grab_global = tk.Misc.grab_set_global
    orig_release = tk.Misc.grab_release
    orig_wait = tk.Misc.wait_visibility
    noop_self = lambda self: None
    noop_wait = lambda self, window=None: None
    set_screen_reader_mode(True)
    tk.Misc.grab_set = noop_self  # type: ignore[method-assign]
    tk.Misc.grab_set_global = noop_self  # type: ignore[method-assign]
    tk.Misc.grab_release = noop_self  # type: ignore[method-assign]
    tk.Misc.wait_visibility = noop_wait  # type: ignore[method-assign]
    try:
        yield
    finally:
        tk.Misc.grab_set = orig_grab  # type: ignore[method-assign]
        tk.Misc.grab_set_global = orig_grab_global  # type: ignore[method-assign]
        tk.Misc.grab_release = orig_release  # type: ignore[method-assign]
        tk.Misc.wait_visibility = orig_wait  # type: ignore[method-assign]
        set_screen_reader_mode(prev_sr)


def _reset_shared_filters(app: gui_anonymizer.AnonymizerGuiApp) -> None:
    """Remet à zéro les variables de filtre, tris et listes entre deux tests."""
    app._force_async_bg = False  # type: ignore[attr-defined]
    app._inflight_async_tasks = {}  # type: ignore[attr-defined]
    app._bg_tasks = {}  # type: ignore[attr-defined]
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
        ("global_bg_var", ""),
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


def acquire_shared_gui_app(
    tmp_root: str, sync_tasks: bool = True
) -> gui_anonymizer.AnonymizerGuiApp:
    """Initialise paresseusement ou réinitialise l'instance unique AnonymizerGuiApp."""
    global _SHARED_APP
    with headless_x11_guards():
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
