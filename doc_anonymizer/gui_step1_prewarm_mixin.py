# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tri léger en arrière-plan et transition immédiate depuis l'Étape 1."""

import os
import threading
import tkinter as tk
from typing import Any, List, Optional, Tuple
from doc_anonymizer.app_activity_logger import AppActivityLogger
from doc_anonymizer.gui_loading_banner import set_loading_banner_state


class GuiStep1PrewarmMixin:
    """Gère le tri léger des dépôts et le passage immédiat à l'étape suivante."""

    controller: Any
    current_ini_var: tk.StringVar

    def _set_step1_loading_visual(
        self, active: bool, detail: str = "", progress: Optional[Tuple[int, int]] = None
    ) -> None:
        """Affiche ou masque le bandeau unifié de l'Étape 1."""
        if not hasattr(self, "step1_loading_box"):
            return
        set_loading_banner_state(
            self.step1_loading_box,  # type: ignore[attr-defined]
            self.step1_loading_text_var,  # type: ignore[attr-defined]
            self.step1_loading_pbar,  # type: ignore[attr-defined]
            active=active,
            message=detail,
            before_widget=getattr(self, "docs_links_box", None),
            progress=progress,
        )

    def _update_step1_bg_label(
        self,
        detail: str,
        token: int = 0,
        progress: Optional[Tuple[int, int]] = None,
    ) -> None:
        """Met à jour la barre globale et le bandeau unifié de l'Étape 1."""
        if getattr(self, "_closing", False):
            return
        if token and token != getattr(self, "_step1_scan_token", 0):
            return
        tasks = getattr(self, "_bg_tasks", {})
        self._bg_tasks = tasks
        if detail:
            tasks["step1_scan"] = detail
        else:
            tasks.pop("step1_scan", None)
        refresh_fn = getattr(self, "_refresh_global_bg_status", None)

        def _sync_ui() -> None:
            """Actualise le bandeau local et global sur le thread UI."""
            self._set_step1_loading_visual(bool(detail), detail, progress=progress)
            if callable(refresh_fn):
                refresh_fn()

        if threading.current_thread() is threading.main_thread():
            _sync_ui()
        elif hasattr(self, "after"):
            try:
                self.after(0, _sync_ui)  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

    def _current_workspace_sig(self, ini_path: str) -> str:
        """Calcule la signature rapide des dépôts locaux d'un dossier."""
        paths = self.controller.resolve_workspace_paths(ini_path)
        return self.controller.ws_manager.compute_sources_signature(paths)

    def _run_step1_scan_worker(self, ini_path: str, token: int = 0) -> None:
        """Classe les dépôts en arrière-plan sans lecture réseau bloquante."""
        moved_c = moved_s = 0
        dups: List[Any] = list()
        try:
            self._update_step1_bg_label(
                "Étape 1 : classement des carnets, SMS et messageries...",
                token,
                progress=(1, 2),
            )
            moved_c, moved_s, dups = self.controller.ws_manager.scan_workspace_step1(
                ini_path
            )
            AppActivityLogger.log_event(
                self.controller.root_dir,
                "ETAPE_1",
                f"Tri terminé ({moved_c} carnet(s), {moved_s} SMS).",
                ini_path=ini_path,
            )
        except Exception as exc:
            AppActivityLogger.log_event(
                self.controller.root_dir,
                "ETAPE_1",
                f"Erreur lors du tri Étape 1 : {exc}",
                level="ERROR",
                ini_path=ini_path,
                exc=exc,
            )
        if token and token != getattr(self, "_step1_scan_token", 0):
            return
        post_sig: str = self._current_workspace_sig(ini_path)
        self._step1_scanning_ini = ""
        self._prewarm_cache_result = (ini_path, post_sig, moved_c, moved_s, dups)
        self._update_step1_bg_label("", token)
        has_new_files: bool = (moved_c > 0) or (moved_s > 0)
        self._dispatch_step1_scan_ui(ini_path, dups, has_new_files)

    def _apply_step1_scan_to_active_page(
        self, dups: List[Any], has_new_files: bool
    ) -> None:
        """Actualise l'écran actif uniquement si le tri a déplacé des sources."""
        cur_page: str = getattr(self, "active_page_key", "")
        if cur_page == "setup" and has_new_files:
            if hasattr(self, "_refresh_contact_filter_list"):
                self._refresh_contact_filter_list()  # type: ignore[attr-defined]
        elif cur_page == "sms" and has_new_files:
            if hasattr(self, "_refresh_sms_number_list"):
                self._refresh_sms_number_list()  # type: ignore[attr-defined]
        elif cur_page == "chats" and has_new_files:
            if hasattr(self, "_refresh_chat_filter_list"):
                self._refresh_chat_filter_list()  # type: ignore[attr-defined]
        elif cur_page == "duplicates" and dups:
            if hasattr(self, "_render_duplicate_filter_tree"):
                self._render_duplicate_filter_tree()  # type: ignore[attr-defined]

    def _dispatch_step1_scan_ui(
        self, ini_path: str, dups: List[Any], has_new_files: bool = False
    ) -> None:
        """Planifie la mise à jour de l'interface après le tri Étape 1."""

        def _finish_ui() -> None:
            """Rafraîchit les compteurs et l'écran actif sans double chargement."""
            if (
                getattr(self, "_closing", False)
                or ini_path != self.current_ini_var.get()
            ):
                return
            self.duplicate_filter_items = list(dups)
            if hasattr(self, "_sync_header_and_sidebar"):
                self._sync_header_and_sidebar()  # type: ignore[attr-defined]
            self._refresh_workspace_counters()  # type: ignore[attr-defined]
            self._apply_step1_scan_to_active_page(dups, has_new_files)

        is_sync: bool = getattr(self, "_sync_docs_tasks", False) and not getattr(
            self, "_force_async_bg", False
        )
        if is_sync:
            _finish_ui()
        elif not getattr(self, "_closing", False) and hasattr(self, "after"):
            try:
                self.after(60, _finish_ui)  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

    def _trigger_silent_prewarm(self, force: bool = False) -> None:
        """Déclenche l'analyse silencieuse de l'étape 1 sans bloquer l'UI."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not os.path.isfile(ini_path):
            return
        cur_sig: str = self._current_workspace_sig(ini_path)
        cached = getattr(self, "_prewarm_cache_result", None)
        if not force and isinstance(cached, tuple) and len(cached) == 5:
            c_ini, c_sig, _, _, _ = cached
            if c_ini == ini_path and c_sig == cur_sig:
                return
        if not force and getattr(self, "_step1_scanning_ini", "") == ini_path:
            return
        token: int = int(getattr(self, "_step1_scan_token", 0)) + 1
        self._step1_scan_token = token
        self._step1_scanning_ini = ini_path
        self._update_step1_bg_label(
            "Étape 1 : analyse des pièces déposées en cours...",
            token,
            progress=(0, 2),
        )
        is_sync: bool = getattr(self, "_sync_docs_tasks", False) and not getattr(
            self, "_force_async_bg", False
        )
        if is_sync:
            self._run_step1_scan_worker(ini_path, token)
            return
        threading.Thread(
            target=self._run_step1_scan_worker, args=(ini_path, token), daemon=True
        ).start()

    def _advance_from_documents(self) -> None:
        """Passe immédiatement vers Doublons (Étape 1 bis) ou Contacts (Étape 2)."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        AppActivityLogger.log_event(
            self.controller.root_dir,
            "NAVIGATION",
            "Passage depuis l'Étape 1 vers l'étape suivante.",
            ini_path=ini_path,
        )
        cur_sig: str = self._current_workspace_sig(ini_path)
        cached = getattr(self, "_prewarm_cache_result", None)
        cache_hit: bool = False
        dups: List[Any] = list()
        if isinstance(cached, tuple) and len(cached) == 5:
            c_ini, c_sig, _, _, c_dups = cached
            if c_ini == ini_path and c_sig == cur_sig:
                dups = list(c_dups)
                cache_hit = True
        if not cache_hit:
            if getattr(self, "_sync_docs_tasks", False):
                _, _, dups = self.controller.ws_manager.scan_workspace_step1(ini_path)
                self._refresh_workspace_counters()  # type: ignore[attr-defined]
            else:
                self._trigger_silent_prewarm()
        self.duplicate_filter_items = dups
        if dups:
            self._show_page("duplicates")  # type: ignore[attr-defined]
        else:
            self._show_page("setup")  # type: ignore[attr-defined]
