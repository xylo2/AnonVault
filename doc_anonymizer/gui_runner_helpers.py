# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Primitives de formatage ETA, préréglages de lots et événements stdout."""

import json
import re
from typing import Any, Dict
from common.core_utils import SharedCoreUtils

_STATS_LIVE_RE = re.compile(r"^\[STATS_LIVE\]\s*(\{.*\})\s*$")
_EXTRACTED_PROGRESS_RE = re.compile(r"^\[(\d+)/(\d+)\]\s+Extrait\s*:")
_ANON_PROGRESS_RE = re.compile(r"^\s*\[Anonymisation\s+(\d+)/(\d+)\]")


def format_elapsed_eta(elapsed_sec: float, processed: int, total: int) -> str:
    """Formate le temps écoulé et le temps restant estimé."""
    elapsed_txt: str = SharedCoreUtils.format_duration(elapsed_sec)
    if processed <= 0 or total <= 0 or processed >= total:
        return f"Temps écoulé : {elapsed_txt}"
    rate: float = processed / max(0.5, elapsed_sec)
    remaining_sec: float = (total - processed) / max(0.01, rate)
    eta_txt: str = SharedCoreUtils.format_duration(remaining_sec)
    return f"Temps écoulé : {elapsed_txt} — Reste estimé : ~{eta_txt}"


def ensure_batch_preset_from_ini(host: Any, ini_path: str) -> None:
    """Synchronise le menu déroulant de profil de lots avec config.ini."""
    var_p = getattr(host, "batch_preset_var", None)
    if var_p is None or not hasattr(host.controller, "get_batch_preset_label"):
        return
    label: str = host.controller.get_batch_preset_label(ini_path)
    if label:
        var_p.set(label)


def apply_live_stats_event(host: Any, stats: Dict[str, Any]) -> None:
    """Met à jour les compteurs et la barre de progression sur [STATS_LIVE]."""
    docs_cnt: int = int(stats.get("docs", 0) or 0)
    host._run_processed_docs = max(
        int(getattr(host, "_run_processed_docs", 0) or 0), docs_cnt
    )
    tot_docs: int = int(getattr(host, "_run_total_docs", 0) or 0)
    if tot_docs > 0 and hasattr(host, "progress"):
        pct: float = min(99.0, (host._run_processed_docs * 100.0) / tot_docs)
        host.progress.configure(mode="determinate", value=pct)
        if hasattr(host, "run_progress_label_var"):
            host.run_progress_label_var.set(
                f"Traitement en cours : {host._run_processed_docs}/{tot_docs} "
                f"({pct:.0f} %)..."
            )


def handle_stdout_line(host: Any, line: str) -> None:
    """Analyse une ligne stdout du sous-processus et actualise l'UI."""
    m_stats = _STATS_LIVE_RE.match(line)
    if m_stats:
        try:
            payload = json.loads(m_stats.group(1))
            if isinstance(payload, dict):
                apply_live_stats_event(host, payload)
        except json.JSONDecodeError:
            pass
        return
    m_prog = _EXTRACTED_PROGRESS_RE.match(line) or _ANON_PROGRESS_RE.match(line)
    if m_prog:
        cur_i, tot_i = int(m_prog.group(1)), int(m_prog.group(2))
        host._run_total_docs = max(int(getattr(host, "_run_total_docs", 0) or 0), tot_i)
        apply_live_stats_event(host, {"docs": cur_i})
    if hasattr(host, "append_log_line"):
        host.append_log_line(line)
