# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Chargement et recomptage asynchrone des candidats d'audit (Étape 7)."""

import json
import os
import threading
import tkinter as tk
from typing import Any, Dict, List, Tuple
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.text_utils import DocumentTextUtils


def load_audit_counts_map(paths: Dict[str, str]) -> Dict[str, int]:
    """Charge les compteurs d'occurrences depuis .anonymization_state.json."""
    state_file: str = os.path.join(paths["results_dir"], ".anonymization_state.json")
    if not os.path.isfile(state_file):
        return {}
    try:
        with open(state_file, "r", encoding="utf-8") as f_st:
            payload = json.load(f_st)
        raw_counts = (
            payload.get("compteur_paires", {}) if isinstance(payload, dict) else {}
        )
        if isinstance(raw_counts, dict):
            normalized_map: Dict[str, int] = {}
            for k, v in raw_counts.items():
                norm_k: str = DocumentTextUtils.normalize_word(str(k))
                if norm_k:
                    normalized_map[norm_k] = normalized_map.get(norm_k, 0) + int(v)
            return normalized_map
    except (OSError, ValueError, json.JSONDecodeError):
        pass
    return {}


def build_initial_audit_rows(
    candidates: List[Tuple[str, str]], counts_map: Dict[str, int]
) -> List[Tuple[str, str, str]]:
    """Construit instantanément les lignes d'audit depuis les compteurs JSON."""
    rows: List[Tuple[str, str, str]] = []
    for cand, raw_alias in candidates:
        occ: int = counts_map.get(DocumentTextUtils.normalize_word(cand), 1)
        disp_alias: str = (
            raw_alias.strip() or AuditAndStateManager.build_default_audit_alias(cand)
        )
        rows.append((f"{occ}x", cand, disp_alias))
    return rows


def compute_exact_audit_rows(
    paths: Dict[str, str],
    candidates: List[Tuple[str, str]],
    counts_map: Dict[str, int],
) -> List[Tuple[str, str, str]]:
    """Recalcule les occurrences exactes de chaque candidat dans les textes."""
    has_trans: bool = bool(
        AuditReviewService._iter_transcription_files(
            paths.get("transcriptions_dir", "")
        )
    )
    rows: List[Tuple[str, str, str]] = []
    for cand, raw_alias in candidates:
        if has_trans:
            occ: int = AuditReviewService.count_candidate_occurrences(paths, cand)
            occ_lbl: str = f"{occ}x" if occ > 0 else "0x (obsolète)"
        else:
            occ = counts_map.get(DocumentTextUtils.normalize_word(cand), 1)
            occ_lbl = f"{occ}x"
        disp_alias: str = (
            raw_alias.strip() or AuditAndStateManager.build_default_audit_alias(cand)
        )
        rows.append((occ_lbl, cand, disp_alias))
    return rows


def start_audit_bg_recount(
    host: Any,
    ini_path: str,
    paths: Dict[str, str],
    candidates: List[Tuple[str, str]],
    counts_map: Dict[str, int],
) -> None:
    """Lance le recomptage exact des occurrences d'audit en arrière-plan."""
    token: int = int(getattr(host, "_audit_recount_token", 0)) + 1
    host._audit_recount_token = token
    if hasattr(host, "_set_background_task"):
        host._set_background_task(
            "audit_recount", "Étape 7 : vérification des occurrences..."
        )

    def _worker() -> None:
        """Calcule les occurrences exactes hors du thread graphique."""
        try:
            rows = compute_exact_audit_rows(paths, candidates, counts_map)
        except Exception:
            rows = []
        if getattr(host, "_closing", False) or not hasattr(host, "after"):
            return
        try:
            host.after(0, lambda: _apply(rows))
        except (RuntimeError, tk.TclError):
            pass

    def _apply(rows: List[Tuple[str, str, str]]) -> None:
        """Met à jour les compteurs du tableau si l'étape 7 est toujours active."""
        if hasattr(host, "_set_background_task"):
            host._set_background_task("audit_recount", "")
        if (
            getattr(host, "_closing", False)
            or token != getattr(host, "_audit_recount_token", 0)
            or ini_path != host.current_ini_var.get()
        ):
            return
        if rows and hasattr(host, "_apply_exact_audit_counts"):
            host._apply_exact_audit_counts(rows)

    threading.Thread(target=_worker, daemon=True).start()
