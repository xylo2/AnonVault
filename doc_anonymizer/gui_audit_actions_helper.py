# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Exécution en lot des décisions d'audit (Étape 7) en arrière-plan."""

import sys
import threading
import tkinter as tk
from typing import Any, Callable, Dict, List, Tuple
from doc_anonymizer.audit_state_manager import AuditAndStateManager


def run_audit_disk_batch(
    host: Any, task_label: str, done_msg: str, work_fn: Callable[[], None]
) -> None:
    """Exécute la persistance audit sur disque sans bloquer l'interface."""
    is_sync: bool = (
        getattr(host, "_sync_docs_tasks", False) or "unittest" in sys.modules
    ) and not getattr(host, "_force_async_bg", False)
    if is_sync:
        work_fn()
        host.status_var.set(done_msg)
        return

    def _bg_worker() -> None:
        """Écrit les décisions sur disque en arrière-plan."""
        try:
            work_fn()
        finally:
            if not getattr(host, "_closing", False) and hasattr(host, "after"):
                try:
                    host.after(0, _finish_bg)
                except (RuntimeError, tk.TclError):
                    pass

    def _finish_bg() -> None:
        """Met à jour la barre de statut à la fin de l'écriture disque."""
        bg_fn = getattr(host, "_set_background_task", None)
        if callable(bg_fn):
            bg_fn("audit_decision", "")
        host.status_var.set(done_msg)

    host.status_var.set(task_label)
    bg_fn = getattr(host, "_set_background_task", None)
    if callable(bg_fn):
        bg_fn("audit_decision", task_label)
    threading.Thread(target=_bg_worker, daemon=True).start()


def apply_audit_state_batch(
    host: Any,
    new_state: str,
    task_label: str,
    done_msg: str,
    persist_fn: Callable[[List[Tuple[str, str, int]]], None],
) -> None:
    """Met à jour immédiatement l'état en mémoire, rafraîchit et persiste."""
    pairs = host._get_selected_audit_pairs()
    if not pairs:
        return
    tree = host.audit_tree
    visible = list(tree.get_children())
    sel = tree.selection()
    vis_idx: int = visible.index(sel[0]) if sel and sel[0] in visible else 0
    items: List[Dict[str, str]] = getattr(host, "_audit_items", [])
    custom_alias: str = (
        host.audit_alias_edit_var.get().strip() if len(pairs) == 1 else ""
    )
    for cand_txt, default_alias, idx in pairs:
        if 0 <= idx < len(items):
            items[idx]["state"] = new_state
            if new_state == "masked":
                items[idx]["alias"] = (
                    custom_alias
                    or default_alias
                    or AuditAndStateManager.build_default_audit_alias(cand_txt)
                )
    host._render_audit_tree(keep_index=vis_idx)
    run_audit_disk_batch(host, task_label, done_msg, lambda: persist_fn(pairs))
