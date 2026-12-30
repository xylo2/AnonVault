# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Chargement et recomptage asynchrone des candidats d'audit (Étape 7)."""

import json
import os
import threading
import tkinter as tk
from typing import Any, Dict, List, Set, Tuple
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


def resolve_candidate_audit_state(
    cand: str,
    raw_alias: str,
    masked_map: Dict[str, str],
    excluded_words: Set[str],
) -> Tuple[str, str]:
    """Détermine l'état ('pending', 'masked', 'ignored') et l'alias actif."""
    low: str = cand.strip().lower()
    if low in masked_map:
        return "masked", masked_map[low]
    toks: List[str] = [t.lower() for t in cand.strip().split() if len(t) >= 2]
    if toks and all(t in excluded_words for t in toks):
        return (
            "ignored",
            raw_alias.strip() or AuditAndStateManager.build_default_audit_alias(cand),
        )
    return (
        "pending",
        raw_alias.strip() or AuditAndStateManager.build_default_audit_alias(cand),
    )


def build_initial_audit_items(
    paths: Dict[str, str],
    candidates: List[Tuple[str, str]],
    counts_map: Dict[str, int],
) -> List[Dict[str, str]]:
    """Construit instantanément les entrées d'audit avec leur décision."""
    masked_map, excluded_words = AuditReviewService.load_audit_decisions(paths)
    items: List[Dict[str, str]] = []
    for cand, raw_alias in candidates:
        occ: int = counts_map.get(DocumentTextUtils.normalize_word(cand), 1)
        state, disp_alias = resolve_candidate_audit_state(
            cand, raw_alias, masked_map, excluded_words
        )
        items.append(
            {
                "occ_lbl": f"{occ}x",
                "candidate": cand,
                "alias": disp_alias,
                "state": state,
            }
        )
    return items


def compute_exact_audit_items(
    paths: Dict[str, str],
    candidates: List[Tuple[str, str]],
    counts_map: Dict[str, int],
) -> List[Dict[str, str]]:
    """Recalcule les occurrences exactes de chaque candidat dans les textes."""
    has_trans: bool = bool(
        AuditReviewService._iter_transcription_files(
            paths.get("transcriptions_dir", "")
        )
    )
    masked_map, excluded_words = AuditReviewService.load_audit_decisions(paths)
    items: List[Dict[str, str]] = []
    for cand, raw_alias in candidates:
        if has_trans:
            occ: int = AuditReviewService.count_candidate_occurrences(paths, cand)
            occ_lbl: str = f"{occ}x" if occ > 0 else "0x (obsolète)"
        else:
            occ = counts_map.get(DocumentTextUtils.normalize_word(cand), 1)
            occ_lbl = f"{occ}x"
        state, disp_alias = resolve_candidate_audit_state(
            cand, raw_alias, masked_map, excluded_words
        )
        items.append(
            {
                "occ_lbl": occ_lbl,
                "candidate": cand,
                "alias": disp_alias,
                "state": state,
            }
        )
    return items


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
            items = compute_exact_audit_items(paths, candidates, counts_map)
        except Exception:
            items = []
        if getattr(host, "_closing", False) or not hasattr(host, "after"):
            return
        try:
            host.after(0, lambda: _apply(items))
        except (RuntimeError, tk.TclError):
            pass

    def _apply(items: List[Dict[str, str]]) -> None:
        """Met à jour les compteurs du tableau si l'étape 7 est toujours active."""
        if hasattr(host, "_set_background_task"):
            host._set_background_task("audit_recount", "")
        if (
            getattr(host, "_closing", False)
            or token != getattr(host, "_audit_recount_token", 0)
            or ini_path != host.current_ini_var.get()
        ):
            return
        if items and hasattr(host, "_apply_exact_audit_counts"):
            host._apply_exact_audit_counts(items)

    threading.Thread(target=_worker, daemon=True).start()
