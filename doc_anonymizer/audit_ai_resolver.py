# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Résolution des pièces citées par l'IA depuis l'index d'audit."""

import json
import os
import re
from typing import Any, Dict, List, Set
from doc_anonymizer.text_utils import DocumentTextUtils


def load_mapping_lookup(paths: Dict[str, str]) -> Dict[str, Dict[str, str]]:
    """Charge l'index des fichiers extraits, sources originales et PIECE_XXX."""
    lookup: Dict[str, Dict[str, str]] = {}
    for map_path in (
        paths.get("mapping_file", ""),
        os.path.join(
            os.path.dirname(paths["audit_report_file"]),
            "source_files_mapping.json",
        ),
    ):
        if not map_path or not os.path.isfile(map_path):
            continue
        try:
            with open(map_path, "r", encoding="utf-8") as f_m:
                payload = json.load(f_m)
            files_map = (
                payload.get("files", payload) if isinstance(payload, dict) else {}
            )
            if isinstance(files_map, dict):
                for k, meta in files_map.items():
                    if isinstance(meta, dict) and meta.get("extracted_file"):
                        entry = {
                            "extracted_file": str(meta.get("extracted_file") or ""),
                            "original_source_file": str(
                                meta.get("original_source_file") or ""
                            ),
                        }
                        lookup[str(k).strip().replace("\\", "/").lower()] = entry
                        pid: str = str(meta.get("piece_id") or "").strip().lower()
                        if pid:
                            lookup[pid] = entry
        except (OSError, json.JSONDecodeError):
            pass
    return lookup


def _resolve_single_extracted_path(
    rel_cand: str,
    lookup: Dict[str, Dict[str, str]],
    ws_root: str,
    trans_dir: str,
) -> tuple[str, str]:
    """Résout le chemin extrait et original pour une référence ou PIECE_XXX."""
    hit = lookup.get(rel_cand.lower()) or next(
        (v for k_l, v in lookup.items() if k_l.endswith(rel_cand.lower())), None
    )
    ext_p, orig_p = (
        (hit.get("extracted_file", ""), hit.get("original_source_file", ""))
        if hit
        else ("", "")
    )
    if (not ext_p or not os.path.isfile(ext_p)) and not re.fullmatch(
        r"piece_\d+", rel_cand, re.I
    ):
        trimmed = re.sub(r"^extracted_texts/", "", rel_cand, flags=re.I)
        for base, r_o in (
            (ws_root, rel_cand),
            (trans_dir, rel_cand),
            (trans_dir, trimmed),
        ):
            cand_p = os.path.normpath(os.path.join(base, r_o))
            if os.path.isfile(cand_p):
                ext_p = cand_p
                break
    return ext_p, orig_p


def resolve_ai_cited_pieces_details(
    paths: Dict[str, str], raw_ai_text: str
) -> List[Dict[str, Any]]:
    """Résout chaque référence anonymisée (PIECE_XXX ou fichier) citée par l'IA."""
    ws_root, trans_dir = paths["workspace_root"], paths["transcriptions_dir"]
    lookup = load_mapping_lookup(paths)
    items: List[Dict[str, Any]] = []
    seen_ext: Set[str] = set()
    ref_rx = re.compile(r"(\bPIECE_\d+\b|[^\s`\"':#<>|;*?]+\.txt)\b", re.I)
    for raw_ln in (raw_ai_text or "").splitlines():
        for m in ref_rx.finditer(raw_ln.strip()):
            rel_cand: str = m.group(1).replace("\\", "/").lstrip("./")
            ext_p, orig_p = _resolve_single_extracted_path(
                rel_cand, lookup, ws_root, trans_dir
            )
            if not ext_p or not os.path.isfile(ext_p):
                continue
            norm_ext = os.path.normpath(ext_p)
            if norm_ext.lower() in seen_ext:
                continue
            seen_ext.add(norm_ext.lower())
            parent_per = os.path.basename(os.path.dirname(os.path.dirname(norm_ext)))
            period = (
                parent_per
                if re.fullmatch(r"20\d{2}-(?:0[1-9]|1[0-2])", parent_per)
                else (
                    DocumentTextUtils.detect_period_in_text(os.path.basename(norm_ext))
                    or "Date non précisée"
                )
            )
            has_orig = bool(orig_p and os.path.isfile(orig_p))
            items.append(
                {
                    "anon_ref": rel_cand,
                    "extracted_file": norm_ext,
                    "original_source_file": os.path.normpath(orig_p) if orig_p else "",
                    "real_label": (
                        os.path.basename(orig_p)
                        if has_orig
                        else os.path.basename(norm_ext)
                    ),
                    "period": period,
                    "status": (
                        "Original disponible" if has_orig else "Transcription seule"
                    ),
                    "selected": True,
                }
            )
    return items
