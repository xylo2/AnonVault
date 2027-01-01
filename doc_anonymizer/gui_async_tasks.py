# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Orchestrateur unique des chargements asynchrones de l'interface."""

import threading
import tkinter as tk
from typing import Any, Callable, Dict, Optional
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_loading_banner import (
    set_loading_banner_state,
    update_banner_worker_slots,
)
from doc_anonymizer.gui_table_utils import make_throttled_ui_progress


class GuiAsyncTaskOrchestrator:
    """Factorise les tâches de fond des écrans (synchrone ou threadé)."""

    @staticmethod
    def is_sync_mode(host: Any) -> bool:
        """Indique si la tâche doit s'exécuter en mode synchrone."""
        if getattr(host, "_force_async_bg", False):
            return False
        if getattr(host, "_sync_docs_tasks", False):
            return True
        return not getattr(host, "_mainloop_active", False)

    @classmethod
    def make_banner_hooks(
        cls, host: Any, banner_widgets: Optional[Dict[str, Any]]
    ) -> tuple[Callable[[str, int, int], None], Callable[[Dict[int, str]], None]]:
        """Construit les rappels régulés de progression et de slots."""
        return cls._build_progress_hooks(host, banner_widgets)

    @classmethod
    def run_workspace_task(
        cls,
        host: Any,
        task_key: str,
        ini_path: str,
        loading_msg: str,
        worker_fn: Callable[[], Any],
        apply_fn: Callable[[Any], None],
        banner_widgets: Optional[Dict[str, Any]] = None,
        track_email_progress: bool = False,
    ) -> bool:
        """Exécute worker_fn en mode synchrone ou threadé sans doublon."""
        if not ini_path:
            return False
        inflight: Dict[str, str] = getattr(host, "_inflight_async_tasks", {})
        host._inflight_async_tasks = inflight
        if cls.is_sync_mode(host):
            try:
                res = worker_fn()
            except Exception:
                res = None
            apply_fn(res)
            return True
        if inflight.get(task_key) == ini_path:
            return False
        inflight[task_key] = ini_path
        cls._set_banner(host, banner_widgets, True, loading_msg, 0, 0, {})
        bg_fn = getattr(host, "_set_background_task", None)
        if callable(bg_fn) and loading_msg:
            bg_fn(task_key, loading_msg)
        cls._spawn_worker(
            host,
            task_key,
            ini_path,
            worker_fn,
            apply_fn,
            banner_widgets,
            track_email_progress,
        )
        return True

    @staticmethod
    def _set_banner(
        host: Any,
        banner_widgets: Optional[Dict[str, Any]],
        active: bool,
        msg: str = "",
        cur: int = 0,
        tot: int = 0,
        slots: Optional[Dict[int, str]] = None,
    ) -> None:
        """Met à jour le bandeau fixe associé à la tâche s'il est configuré."""
        if not banner_widgets:
            return
        box = banner_widgets.get("box")
        txt_var = banner_widgets.get("text_var")
        pbar = banner_widgets.get("pbar")
        if box is None or txt_var is None or pbar is None:
            return
        page_key: str = str(banner_widgets.get("page_key") or "")
        if (
            active
            and page_key
            and getattr(host, "active_page_key", page_key) != page_key
        ):
            return
        prog = (cur, tot) if tot > 0 else None
        set_loading_banner_state(
            box,
            txt_var,
            pbar,
            active=active,
            message=msg,
            before_widget=banner_widgets.get("before_widget"),
            progress=prog,
            worker_slots=slots,
        )

    @classmethod
    def _build_progress_hooks(
        cls, host: Any, banner_widgets: Optional[Dict[str, Any]]
    ) -> tuple[Callable[[str, int, int], None], Callable[[Dict[int, str]], None]]:
        """Construit les rappels régulés de progression et de slots."""
        on_prog = make_throttled_ui_progress(
            host,
            lambda m, c, t: cls._set_banner(host, banner_widgets, True, m, c, t),
        )

        def _on_slots(slots: Dict[int, str]) -> None:
            """Relaye les emplacements actifs de threads vers le bandeau UI."""
            if getattr(host, "_closing", False) or not hasattr(host, "after"):
                return
            box = banner_widgets.get("box") if banner_widgets else None
            if box is None:
                return
            try:
                host.after(0, lambda s=dict(slots): update_banner_worker_slots(box, s))
            except (RuntimeError, tk.TclError):
                pass

        return on_prog, _on_slots

    @classmethod
    def _spawn_worker(
        cls,
        host: Any,
        task_key: str,
        ini_path: str,
        worker_fn: Callable[[], Any],
        apply_fn: Callable[[Any], None],
        banner_widgets: Optional[Dict[str, Any]],
        track_email_progress: bool,
    ) -> None:
        """Démarre le thread secondaire et restitue le résultat sur l'UI."""
        hooks = (
            cls._build_progress_hooks(host, banner_widgets)
            if track_email_progress
            else (None, None)
        )

        def _bg() -> None:
            """Exécute la tâche lourde hors du thread graphique."""
            if track_email_progress:
                EmailArchiveIndexCache.set_progress_callback(hooks[0], hooks[1])
            try:
                result = worker_fn()
            except Exception:
                result = None
            finally:
                if track_email_progress:
                    EmailArchiveIndexCache.set_progress_callback(None, None)

            def _ui() -> None:
                """Finalise la tâche sur le thread principal Tkinter."""
                inflight: Dict[str, str] = getattr(host, "_inflight_async_tasks", {})
                if inflight.get(task_key) == ini_path:
                    inflight.pop(task_key, None)
                cls._set_banner(host, banner_widgets, False)
                bg_fn = getattr(host, "_set_background_task", None)
                if callable(bg_fn):
                    bg_fn(task_key, "")
                if getattr(host, "_closing", False):
                    return
                if getattr(host, "current_ini_var").get() != ini_path:
                    return
                apply_fn(result)

            if not getattr(host, "_closing", False) and hasattr(host, "after"):
                try:
                    host.after(0, _ui)
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()
