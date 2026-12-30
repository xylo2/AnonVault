# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Aides de décodage des flux JSON en direct et d'écriture du journal (Étape 6)."""

import json
from typing import Any, Dict
from doc_anonymizer.gui_run_page_builder import update_run_worker_slots


def apply_worker_slots_line(host: Any, stripped: str, prefix: str) -> bool:
    """Met à jour les emplacements fixes par thread depuis [WORKER_SLOTS]."""
    if not stripped.startswith(prefix):
        return False
    host._ensure_run_page_ready()
    try:
        loaded = json.loads(stripped[len(prefix) :].strip())
    except (ValueError, json.JSONDecodeError):
        return True
    if isinstance(loaded, dict):
        slots: Dict[int, str] = {
            int(k): host._sanitize_technical_log(str(v))
            for k, v in loaded.items()
            if str(k).isdigit()
        }
        update_run_worker_slots(host, slots)
    return True


def apply_live_stats_line(host: Any, stripped: str, prefix: str) -> bool:
    """Met à jour en direct les 5 tuiles depuis [STATS_LIVE]."""
    if not stripped.startswith(prefix):
        return False
    host._ensure_run_page_ready()
    try:
        data = json.loads(stripped[len(prefix) :].strip())
    except (ValueError, json.JSONDecodeError):
        return True
    stat_map = getattr(host, "stat_vars", None)
    if isinstance(data, dict) and isinstance(stat_map, dict):
        for k in ("docs", "names", "coords", "ids", "locs"):
            if k in data and k in stat_map:
                stat_map[k].set(str(int(data[k])))
    return True


def append_log_to_widget(host: Any, safe_line: str) -> None:
    """Écrit une ligne anonymisée dans la zone de journal défilante."""
    log_widget = getattr(host, "log_text", None)
    if log_widget is not None:
        log_widget.configure(state="normal")
        log_widget.insert("end", safe_line + "\n")
        log_widget.see("end")
        log_widget.configure(state="disabled")
