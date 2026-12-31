# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
# -*- coding: utf-8 -*-
"""
Interface graphique principale d'AnonVault — Pièces protégées.

License: GNU GPL v3
"""

import os
import subprocess
import sys
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple

ROOT_DIR: str = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import desktop_app_kit as _gw
from desktop_app_kit import (
    HAS_CTK,
    UI_COLORS,
    configure_ttk_styles,
    ctk,
    load_saved_ui_font_scale,
    set_screen_reader_mode,
)
from desktop_app_kit.startup_error import (
    run_with_optional_error_dialog as _run_with_optional_error_dialog,
    show_startup_error_dialog as _show_startup_error_dialog,
)
from doc_anonymizer.gui_audit_export_mixin import GuiAuditExportMixin
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.gui_navigation_mixin import GuiNavigationMixin
from doc_anonymizer.gui_pages import GuiPagesMixin
from doc_anonymizer.gui_runner_mixin import GuiRunnerMixin
from doc_anonymizer.gui_tables_mixin import GuiTablesMixin
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin

_ENV_SR: str = os.environ.get("ANONYMIZER_SCREEN_READER", "").strip().lower()
if "--screen-reader" in sys.argv or _ENV_SR in {"1", "true", "yes"}:
    set_screen_reader_mode(True)

_BaseTkWindow: Any = (
    tk.Tk
    if _gw.SCREEN_READER_MODE
    else (ctk.CTk if (HAS_CTK and ctk is not None) else tk.Tk)
)
class AnonymizerGuiApp(
    GuiWindowLifecycleMixin,
    GuiNavigationMixin,
    GuiPagesMixin,
    GuiTablesMixin,
    GuiRunnerMixin,
    GuiAuditExportMixin,
    _BaseTkWindow,
):
    """Fenêtre principale moderne et accessible (clavier, zoom et lecteur d'écran)."""

    def __init__(self, skip_startup_gate: bool = False) -> None:
        """Initialise la fenêtre principale et construit les écrans."""
        super().__init__()
        self.title("AnonVault — Pièces protégées")
        self._apply_window_icon()
        scr_w: int = self.winfo_screenwidth()
        scr_h: int = self.winfo_screenheight()
        win_w: int = min(1180, max(980, scr_w - 60))
        win_h: int = min(820, max(680, scr_h - 80))
        pos_x: int = max(0, (scr_w - win_w) // 2)
        pos_y: int = max(0, (scr_h - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.minsize(960, 660)
        self._maximized_once: bool = False
        if HAS_CTK and ctk is not None and isinstance(self, ctk.CTk):
            self.configure(fg_color=UI_COLORS["bg"])
        else:
            self.configure(bg=UI_COLORS["bg"])
        self.controller: AnonymizerGuiController = AnonymizerGuiController(ROOT_DIR)
        self._ui_prefs_file: str = os.path.join(
            self.controller.workspaces_base_dir, ".ui_preferences.json"
        )
        load_saved_ui_font_scale(self._ui_prefs_file)
        self.workspaces: List[Tuple[str, str]] = list()
        self.workflow_mode: str = "ia"
        self.current_ini_var: tk.StringVar = tk.StringVar()
        self.active_ws_badge_var: tk.StringVar = tk.StringVar(value="Dossier : aucun")
        self.mode_badge_var: tk.StringVar = tk.StringVar(
            value="Objectif : IA (Anonymisé)"
        )
        self.new_ws_name_var: tk.StringVar = tk.StringVar()
        self.status_var: tk.StringVar = tk.StringVar(
            value="Prêt — Navigation clavier (Tab / Entrée / Ctrl+F / Alt+Flèches) "
            "& Lecteur d'écran disponibles."
        )
        self.is_running: bool = False
        self._closing: bool = False
        self._mainloop_active: bool = False
        self.current_proc: Optional[subprocess.Popen] = None
        self.pages: Dict[str, Any] = {}
        self.nav_buttons: Dict[str, Any] = {}
        self.active_page_key: str = "gate"
        self.log_visible: bool = False
        self.contact_filter_items: List[Dict[str, Any]] = list()
        self.sms_filter_items: List[Dict[str, Any]] = list()
        self.chat_filter_items: List[Dict[str, Any]] = list()
        self.deanon_files: List[str] = list()
        self.deanon_proposals: List[Dict[str, Any]] = list()
        self.contact_sort_col: str = "alias"
        self.contact_sort_reverse: bool = False
        self.sms_sort_col: str = "count"
        self.sms_sort_reverse: bool = True
        self.chat_sort_col: str = "count"
        self.chat_sort_reverse: bool = True
        self.relaunch_screen_reader: Optional[bool] = None
        self._last_focus_refresh_ts: float = 0.0
        configure_ttk_styles(self)
        self._bind_global_shortcuts()
        self._build_layout()
        self._bind_gate_return_keys()
        self._refresh_workspaces()
        if skip_startup_gate and self.workspaces:
            _, first_ini = next(iter(self.workspaces))
            self._refresh_workspaces(select_ini=first_ini)
            self._set_workflow_mode("ia", navigate=True)
        else:
            self._show_page("gate")
        self.after(80, self._maximize_main_window)
        self.after(200, self._enable_windows_drag_and_drop)

    def _apply_window_icon(self) -> None:
        """Génère si besoin et applique l'icône PNG/ICO de la fenêtre."""
        assets_dir: str = os.path.join(ROOT_DIR, "assets")
        png_path: str = os.path.join(assets_dir, "anonvault_icon.png")
        ico_path: str = os.path.join(assets_dir, "anonvault_icon.ico")
        if not os.path.isfile(png_path) or not os.path.isfile(ico_path):
            try:
                from tools.generate_app_icon import AppIconGenerator

                AppIconGenerator.export_icons(output_dir=assets_dir)
            except Exception:
                pass
        if os.path.isfile(png_path):
            try:
                self._app_icon_photo = tk.PhotoImage(file=png_path)
                self.iconphoto(True, self._app_icon_photo)
            except tk.TclError:
                pass
        if os.name == "nt" and os.path.isfile(ico_path):
            try:
                self.iconbitmap(default=ico_path)
            except tk.TclError:
                pass
    def _toggle_screen_reader_mode(self) -> None:
        """Redémarre l'interface en activant ou désactivant le mode lecteur d'écran."""
        target_sr: bool = not _gw.SCREEN_READER_MODE
        self._flush_and_cancel_pending_timers()
        cmd: List[str] = [
            sys.executable,
            os.path.abspath(__file__),
            "--gui-errors",
        ]
        if target_sr:
            cmd.append("--screen-reader")
        env = {
            **os.environ,
            "ANONYMIZER_SCREEN_READER": "1" if target_sr else "0",
        }
        subprocess.Popen(cmd, cwd=ROOT_DIR, env=env)
        try:
            self.destroy()
        except Exception:
            pass
        os._exit(0)

    def destroy(self) -> None:
        """Nettoie les timers avant de détruire la fenêtre principale."""
        self._closing = True
        self._flush_and_cancel_pending_timers()
        try:
            self.tk.eval("proc ttk::ThemeChanged {} {}")
        except Exception:
            pass
        super().destroy()


def show_startup_error_dialog(exc: BaseException, details: str) -> None:
    """Affiche une boîte de dialogue en cas d'erreur critique au démarrage."""
    _ico = os.path.join(ROOT_DIR, "assets", "anonvault_icon.ico")
    _show_startup_error_dialog(
        exc, details, app_title="AnonVault — Pièces protégées", ico_path=_ico
    )


def _run_app_loop() -> None:
    """Boucle principale relançant la fenêtre en cas de bascule lecteur d'écran."""
    while True:
        app = AnonymizerGuiApp()
        app._mainloop_active = True
        app.mainloop()
        if app.relaunch_screen_reader is None:
            break
        set_screen_reader_mode(app.relaunch_screen_reader)


def run_with_optional_error_dialog(enable_gui_errors: bool = False) -> int:
    """Exécute l'application avec capture optionnelle des exceptions de démarrage."""
    _ico = os.path.join(ROOT_DIR, "assets", "anonvault_icon.ico")
    return _run_with_optional_error_dialog(
        _run_app_loop,
        enable_gui_errors=enable_gui_errors,
        app_title="AnonVault — Pièces protégées",
        ico_path=_ico,
    )


def main(argv: Optional[List[str]] = None) -> int:
    """Point d'entrée CLI de l'interface graphique AnonVault."""
    args: List[str] = sys.argv[1:] if argv is None else argv
    if "--screen-reader" in args or _ENV_SR in {"1", "true", "yes"}:
        set_screen_reader_mode(True)
    enable_gui_errors: bool = "--gui-errors" in args or os.environ.get(
        "ANONYMIZER_GUI_ERRORS", ""
    ).strip().lower() in {"1", "true", "yes"}
    return run_with_optional_error_dialog(enable_gui_errors=enable_gui_errors)


if __name__ == "__main__":
    sys.exit(main())
