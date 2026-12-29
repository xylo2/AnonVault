# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Cycle de vie de la fenêtre principale, raccourcis clavier, zoom et timers."""

import os
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox
from typing import Any, Optional
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_dialogs import ExportGuideDialog
from doc_anonymizer.gui_shortcuts_helper import (
    bind_global_window_shortcuts,
    clear_active_page_search,
    focus_active_page_search,
    maximize_window_once,
    step_workflow_page,
)
from doc_anonymizer.gui_widgets import set_ui_font_scale
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsDialog


class GuiWindowLifecycleMixin:
    """Gère la géométrie, les raccourcis clavier, le zoom et la fermeture propre."""

    _closing: bool
    is_running: bool
    current_proc: Optional[subprocess.Popen]
    active_page_key: str
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    nav_buttons: dict[str, Any]
    controller: Any
    _ui_prefs_file: str

    def _maximize_main_window(self) -> None:
        """Passe la fenêtre principale en mode maximisé une seule fois."""
        maximize_window_once(self)

    def _bind_global_shortcuts(self) -> None:
        """Associe les raccourcis clavier globaux de l'application."""
        bind_global_window_shortcuts(self)

    def _bind_gate_return_keys(self) -> None:
        """Permet de valider l'écran d'accueil avec la touche Entrée."""
        me: Any = self
        on_ok = me._confirm_gate_and_workspace
        for attr_name in (
            "entry_gate_new",
            "ent_gate_new",
            "ent_gate_new_name",
            "combo_gate_ws",
        ):
            widget = getattr(self, attr_name, None)
            if widget is not None:
                widget.bind("<Return>", lambda _e: on_ok())

    def _clear_active_search(self, _event: object = None) -> None:
        """Efface le champ de recherche actif lors de l'appui sur Échap."""
        clear_active_page_search(self)

    def _step_page(self, delta: int) -> None:
        """Navigue vers l'étape précédente ou suivante via Alt+Flèches."""
        step_workflow_page(self, delta)

    def _has_workspace_sources_changed_on_focus(self, ini_path: str) -> bool:
        """Indique si la signature des sources a évolué depuis le dernier focus."""
        if not hasattr(self, "_current_workspace_sig"):
            return True
        me: Any = self
        cur_sig: str = me._current_workspace_sig(ini_path)
        prev_sig = getattr(self, "_last_focus_sources_sig", None)
        if prev_sig == (ini_path, cur_sig):
            return False
        self._last_focus_sources_sig = (ini_path, cur_sig)
        return True

    def _apply_focus_refresh_ui(self, ini_path: str) -> None:
        """Actualise l'écran actif après détection d'un changement de sources."""
        me: Any = self
        if self._closing or self.is_running or self.current_ini_var.get() != ini_path:
            return
        if self.active_page_key in {"documents", "setup"}:
            me._refresh_workspace_counters()
        if self.active_page_key == "setup":
            me._refresh_contact_filter_list()
        elif self.active_page_key == "sms":
            self.controller.auto_organize_dropped_files(ini_path)
            me._refresh_sms_number_list()
        elif self.active_page_key == "chats":
            self.controller.auto_organize_dropped_files(ini_path)
            me._refresh_chat_filter_list()

    def _on_window_focus_in(self, event: Any = None) -> None:
        """Vérifie en arrière-plan si les sources ont changé au retour de focus."""
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        if (
            event is not None
            and event.widget is not self
            or self._closing
            or self.is_running
            or not ini_path
            or self.active_page_key not in {"documents", "setup", "sms", "chats"}
        ):
            return
        now: float = time.monotonic()
        if (now - me._last_focus_refresh_ts) < 2.0:
            return
        me._last_focus_refresh_ts = now
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            if self._has_workspace_sources_changed_on_focus(ini_path):
                self._apply_focus_refresh_ui(ini_path)
            return

        def _worker() -> None:
            """Calcule la signature des sources sans bloquer l'interface."""
            try:
                changed: bool = self._has_workspace_sources_changed_on_focus(ini_path)
            except Exception:
                changed = False
            if changed and not self._closing and hasattr(self, "after"):
                try:
                    me.after(0, lambda: self._apply_focus_refresh_ui(ini_path))
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def _focus_contact_search(self, _event: object = None) -> str:
        """Place le curseur dans la barre de recherche de l'écran actif."""
        return focus_active_page_search(self)

    def _sync_sidebar_width_for_scale(self, scale: float) -> None:
        """Adapte la largeur du menu latéral et le libellé 100 % au zoom."""
        me: Any = self
        pct_lbl: str = f"{int(round(scale * 100))} %"
        if hasattr(self, "zoom_pct_var"):
            me.zoom_pct_var.set(pct_lbl)
        if hasattr(self, "btn_zoom_reset"):
            try:
                me.btn_zoom_reset.configure(text=pct_lbl)
            except tk.TclError:
                pass
        if hasattr(self, "sidebar"):
            try:
                me.sidebar.configure(width=int(round(212 * max(1.0, scale))))
            except tk.TclError:
                pass
        if hasattr(self, "_sync_header_and_sidebar"):
            me._sync_header_and_sidebar()

    def _adjust_font_scale(self, delta: float) -> None:
        """Augmente ou réduit la taille globale des polices."""
        new_scale: float = set_ui_font_scale(
            _gw.UI_FONT_SCALE + delta, prefs_path=self._ui_prefs_file
        )
        self._sync_sidebar_width_for_scale(new_scale)
        self.status_var.set(
            f"Taille du texte ajustée à {int(round(new_scale * 100))} %."
        )

    def _reset_font_scale(self) -> None:
        """Réinitialise la taille globale des polices à 100 %."""
        new_scale: float = set_ui_font_scale(1.0, prefs_path=self._ui_prefs_file)
        self._sync_sidebar_width_for_scale(new_scale)
        self.status_var.set("Taille du texte réinitialisée à 100 %.")

    def _on_workspace_settings_saved(self, ini_path: str) -> None:
        """Propose de recalculer les lots après modification des réglages."""
        me: Any = self
        self.status_var.set("Paramètres du dossier enregistrés dans config.ini.")
        paths = self.controller.resolve_workspace_paths(ini_path)
        res_dir: str = paths.get("results_dir", "")
        has_existing_lots: bool = os.path.isdir(res_dir) and any(
            entry.startswith(("batch_", "lot_")) for entry in os.listdir(res_dir)
        )
        if has_existing_lots and messagebox.askyesno(
            "Recalculer les lots anonymisés ?",
            "Les paramètres d'anonymisation ont été mis à jour.\n\n"
            "Voulez-vous recalculer immédiatement tous les lots déjà générés "
            "avec ces nouveaux réglages ?",
        ):
            me._start_job("reset_anonymize_only")

    def _open_workspace_settings_dialog(self) -> None:
        """Ouvre la boîte de dialogue des paramètres du dossier actif."""
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not os.path.isfile(ini_path):
            messagebox.showwarning(
                "Dossier requis", "Ouvrez ou créez d'abord un dossier."
            )
            return
        WorkspaceSettingsDialog(
            me,
            ini_path=ini_path,
            on_saved=lambda: self._on_workspace_settings_saved(ini_path),
        )

    def _show_calendar_export_popup(self) -> None:
        """Affiche l'aide d'export sur l'onglet Agenda."""
        me: Any = self
        ExportGuideDialog(me, initial_tab=0)

    def _open_help_dialog(self, initial_tab: int = 0) -> None:
        """Affiche la fenêtre d'aide sur l'onglet demandé."""
        me: Any = self
        ExportGuideDialog(me, initial_tab=initial_tab)

    def _show_export_guide_popup(self) -> None:
        """Affiche le guide pas-à-pas d'export des données."""
        me: Any = self
        ExportGuideDialog(me, initial_tab=0)

    def _flush_and_cancel_pending_timers(self) -> None:
        """Sauvegarde les sélections en attente et annule les timers Tkinter."""
        me: Any = self
        timers = (
            ("_contact_save_after_id", me._persist_contact_filter_now),
            ("_sms_save_after_id", me._persist_sms_filter_now),
            ("_chat_save_after_id", me._persist_chat_filter_now),
        )
        for timer_attr, flush_fn in timers:
            tid = getattr(self, timer_attr, None)
            if tid is not None:
                try:
                    me.after_cancel(tid)
                except Exception:
                    pass
                setattr(self, timer_attr, None)
                try:
                    flush_fn()
                except Exception:
                    pass
        try:
            for after_id in me.tk.call("after", "info"):
                try:
                    me.after_cancel(after_id)
                except Exception:
                    pass
        except Exception:
            pass

    def _on_close_requested(self) -> None:
        """Gère la fermeture propre de la fenêtre et l'arrêt du sous-processus."""
        me: Any = self
        if self._closing:
            return
        if self.is_running and self.current_proc and self.current_proc.poll() is None:
            if not messagebox.askyesno(
                "Traitement en cours", "Interrompre et fermer ?"
            ):
                return
        self._closing = True
        if self.current_proc is not None and self.current_proc.poll() is None:
            try:
                self.current_proc.terminate()
                self.current_proc.kill()
            except OSError:
                pass
        self._flush_and_cancel_pending_timers()
        try:
            me.quit()
            me.destroy()
        except Exception:
            pass
