# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Cycle de vie de la fenêtre principale, raccourcis clavier, zoom et timers."""

import os
import subprocess
import time
import tkinter as tk
from tkinter import messagebox
from typing import Any, List, Optional
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_dialogs import ExportGuideDialog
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
        """Passe la fenêtre principale en mode maximisé une seule fois au démarrage."""
        if self._closing or getattr(self, "_maximized_once", False):
            return
        self._maximized_once = True
        try:
            self.wm_state("zoomed")  # type: ignore[attr-defined]
            return
        except tk.TclError:
            pass
        try:
            self.wm_attributes("-zoomed", True)  # type: ignore[attr-defined]
            return
        except tk.TclError:
            pass
        try:
            screen_w: int = max(960, int(self.winfo_screenwidth()))  # type: ignore[attr-defined]
            screen_h: int = max(660, int(self.winfo_screenheight()))  # type: ignore[attr-defined]
            self.geometry(f"{screen_w}x{screen_h}+0+0")  # type: ignore[attr-defined]
        except tk.TclError:
            pass

    def _bind_global_shortcuts(self) -> None:
        """Associe les raccourcis clavier globaux de l'application."""
        self.protocol("WM_DELETE_WINDOW", self._on_close_requested)  # type: ignore[attr-defined]
        self.bind("<FocusIn>", self._on_window_focus_in)  # type: ignore[attr-defined]
        self.bind_all("<Control-f>", self._focus_contact_search)  # type: ignore[attr-defined]
        self.bind_all("<Control-F>", self._focus_contact_search)  # type: ignore[attr-defined]
        self.bind_all("<Control-plus>", lambda _e: self._adjust_font_scale(0.1))  # type: ignore[attr-defined]
        self.bind_all("<Control-equal>", lambda _e: self._adjust_font_scale(0.1))  # type: ignore[attr-defined]
        self.bind_all("<Control-minus>", lambda _e: self._adjust_font_scale(-0.1))  # type: ignore[attr-defined]
        self.bind_all("<Control-0>", lambda _e: self._reset_font_scale())  # type: ignore[attr-defined]
        self.bind_all("<Escape>", self._clear_active_search)  # type: ignore[attr-defined]
        self.bind_all("<Alt-Left>", lambda _e: self._step_page(-1))  # type: ignore[attr-defined]
        self.bind_all("<Alt-Right>", lambda _e: self._step_page(1))  # type: ignore[attr-defined]

    def _bind_gate_return_keys(self) -> None:
        """Permet de valider l'écran d'accueil avec la touche Entrée."""
        for attr_name in (
            "entry_gate_new",
            "ent_gate_new",
            "ent_gate_new_name",
            "combo_gate_ws",
        ):
            widget = getattr(self, attr_name, None)
            if widget is not None:
                widget.bind("<Return>", lambda _e: self._confirm_gate_and_workspace())  # type: ignore[attr-defined]

    def _clear_active_search(self, _event: object = None) -> None:
        """Efface le champ de recherche actif lors de l'appui sur Échap."""
        mapping = {
            "setup": ("ent_contact_search", self._on_contact_search_typed),  # type: ignore[attr-defined]
            "sms": ("ent_sms_search", self._on_sms_search_typed),  # type: ignore[attr-defined]
            "chats": ("ent_chat_search", self._on_chat_search_typed),  # type: ignore[attr-defined]
        }
        pair = mapping.get(self.active_page_key)
        if pair and hasattr(self, next(iter(pair))):
            ent_name, refresh_cb = pair
            getattr(self, ent_name).delete(0, "end")
            refresh_cb()

    def _step_page(self, delta: int) -> None:
        """Navigue vers l'étape précédente ou suivante via Alt+Flèches."""
        ini_p: str = self.current_ini_var.get()
        if not ini_p:
            return
        if self.active_page_key == "documents" and delta > 0:
            self._advance_from_documents()  # type: ignore[attr-defined]
            return
        if self.active_page_key == "duplicates":
            self._show_page("setup" if delta > 0 else "documents")  # type: ignore[attr-defined]
            return
        if self.active_page_key == "setup" and delta < 0:
            self._go_back_from_setup()  # type: ignore[attr-defined]
            return
        order: List[str] = list(self.nav_buttons.keys())
        if self.active_page_key in order:
            idx: int = order.index(self.active_page_key) + delta
            if 0 <= idx < len(order):
                self._show_page(order[idx])  # type: ignore[attr-defined]

    def _on_window_focus_in(self, event: Any = None) -> None:
        """Rafraîchit les listes lorsque la fenêtre reprend le focus."""
        if (
            event is not None
            and event.widget is not self
            or self._closing
            or self.is_running
            or not self.current_ini_var.get()
        ):
            return
        now: float = time.monotonic()
        if (now - self._last_focus_refresh_ts) < 1.5:  # type: ignore[attr-defined]
            return
        self._last_focus_refresh_ts = now
        if self.active_page_key in {"documents", "setup"}:
            self._refresh_workspace_counters()  # type: ignore[attr-defined]
        if self.active_page_key == "setup":
            self._refresh_contact_filter_list()  # type: ignore[attr-defined]
        elif self.active_page_key == "sms":
            self.controller.auto_organize_dropped_files(self.current_ini_var.get())
            self._refresh_sms_number_list()  # type: ignore[attr-defined]
        elif self.active_page_key == "chats":
            self.controller.auto_organize_dropped_files(self.current_ini_var.get())
            self._refresh_chat_filter_list()  # type: ignore[attr-defined]

    def _focus_contact_search(self, _event: object = None) -> str:
        """Place le curseur dans la barre de recherche de l'écran actif."""
        targets = {
            "setup": "ent_contact_search",
            "sms": "ent_sms_search",
            "chats": "ent_chat_search",
        }
        attr: str = targets.get(self.active_page_key, "")
        if attr and hasattr(self, attr):
            getattr(self, attr).focus_set()
        return "break"

    def _sync_sidebar_width_for_scale(self, scale: float) -> None:
        """Adapte la largeur du menu latéral et le libellé 100 % au facteur de zoom."""
        pct_lbl: str = f"{int(round(scale * 100))} %"
        if hasattr(self, "zoom_pct_var"):
            self.zoom_pct_var.set(pct_lbl)
        if hasattr(self, "btn_zoom_reset"):
            try:
                self.btn_zoom_reset.configure(text=pct_lbl)
            except tk.TclError:
                pass
        if hasattr(self, "sidebar"):
            try:
                self.sidebar.configure(width=int(round(236 * max(1.0, scale))))  # type: ignore[attr-defined]
            except tk.TclError:
                pass
        if hasattr(self, "_sync_header_and_sidebar"):
            self._sync_header_and_sidebar()  # type: ignore[attr-defined]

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
            self._start_job("reset_anonymize_only")  # type: ignore[attr-defined]

    def _open_workspace_settings_dialog(self) -> None:
        """Ouvre la boîte de dialogue des paramètres du dossier actif."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not os.path.isfile(ini_path):
            messagebox.showwarning(
                "Dossier requis", "Ouvrez ou créez d'abord un dossier."
            )
            return
        WorkspaceSettingsDialog(
            self,
            ini_path=ini_path,
            on_saved=lambda: self._on_workspace_settings_saved(ini_path),
        )  # type: ignore[arg-type]

    def _show_calendar_export_popup(self) -> None:
        """Affiche l'aide d'export sur l'onglet Agenda."""
        ExportGuideDialog(self, initial_tab=0)  # type: ignore[arg-type]

    def _open_help_dialog(self, initial_tab: int = 0) -> None:
        """Affiche la fenêtre d'aide sur l'onglet demandé."""
        ExportGuideDialog(self, initial_tab=initial_tab)  # type: ignore[arg-type]

    def _show_export_guide_popup(self) -> None:
        """Affiche le guide pas-à-pas d'export des données."""
        ExportGuideDialog(self, initial_tab=0)  # type: ignore[arg-type]

    def _flush_and_cancel_pending_timers(self) -> None:
        """Sauvegarde les sélections en attente et annule les timers Tkinter."""
        for timer_attr, flush_fn in (
            ("_contact_save_after_id", self._persist_contact_filter_now),  # type: ignore[attr-defined]
            ("_sms_save_after_id", self._persist_sms_filter_now),  # type: ignore[attr-defined]
            ("_chat_save_after_id", self._persist_chat_filter_now),  # type: ignore[attr-defined]
        ):
            tid = getattr(self, timer_attr, None)
            if tid is not None:
                try:
                    self.after_cancel(tid)  # type: ignore[attr-defined]
                except Exception:
                    pass
                setattr(self, timer_attr, None)
                try:
                    flush_fn()
                except Exception:
                    pass
        try:
            for after_id in self.tk.call("after", "info"):  # type: ignore[attr-defined]
                try:
                    self.after_cancel(after_id)  # type: ignore[attr-defined]
                except Exception:
                    pass
        except Exception:
            pass

    def _on_close_requested(self) -> None:
        """Gère la fermeture propre de la fenêtre et l'arrêt du sous-processus."""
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
            self.quit()  # type: ignore[attr-defined]
            self.destroy()  # type: ignore[attr-defined]
        except Exception:
            pass
