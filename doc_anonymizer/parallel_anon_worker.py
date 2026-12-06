# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Worker multi-processus pour le masquage et l'audit des transcriptions."""

import os
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.deanon_vault import DeanonVaultManager
from doc_anonymizer.residual_name_scanner import ResidualNameScanner
from doc_anonymizer.sensitive_masker import SensitiveTextMasker

_WORKER_STATE: Dict[str, Any] = {}


def init_anon_worker(config_path: str, manual_only: bool = False) -> None:
    """Initialise une fois par processus worker la configuration, règles et regex."""
    cfg = PipelineConfig(config_path)
    rules = ContactRulesLoader(cfg, manual_only=manual_only)
    rules.load_all()
    vault_path: str = os.path.join(
        os.path.dirname(cfg.audit_report_file), "deanon_vault.json"
    )
    vault = DeanonVaultManager(vault_path)
    masker = SensitiveTextMasker(cfg, rules, manual_only=manual_only, vault=vault)
    masker.sync_dynamic_counters()
    masker.compile_patterns()
    scanner = ResidualNameScanner(cfg, rules)
    _WORKER_STATE.clear()
    _WORKER_STATE["masker"] = masker
    _WORKER_STATE["scanner"] = scanner
    _WORKER_STATE["vault"] = vault
    _WORKER_STATE["manual_only"] = manual_only


def process_transcription_in_worker(
    norm_path: str,
) -> Optional[
    Tuple[
        str,
        str,
        str,
        str,
        Dict[str, int],
        List[str],
        List[Tuple[str, str, str]],
    ]
]:
    """Masque une transcription et extrait les candidats résiduels dans un worker."""
    try:
        with open(norm_path, "r", encoding="utf-8", errors="ignore") as f_in:
            raw_text: str = f_in.read()
    except OSError:
        return None
    masker: SensitiveTextMasker = _WORKER_STATE["masker"]
    scanner: ResidualNameScanner = _WORKER_STATE["scanner"]
    vault: DeanonVaultManager = _WORKER_STATE["vault"]
    manual_only: bool = bool(_WORKER_STATE.get("manual_only", False))
    vault._records.clear()
    vault._forward_index.clear()
    file_stats: Dict[str, int] = {}
    anon_text: str = masker.anonymize_text(raw_text, stats_collector=file_stats)
    anon_header_path: str = masker.anonymize_text(norm_path)
    candidates: List[str] = (
        [] if manual_only else scanner.extract_candidates_from_text(anon_text)
    )
    vault_entries: List[Tuple[str, str, str]] = []
    for token, info in vault._records.items():
        if not isinstance(info, dict):
            continue
        cat: str = str(info.get("category") or "Coffre")
        variants = info.get("variants", {})
        if isinstance(variants, dict):
            for orig_val in variants:
                vault_entries.append((token, str(orig_val), cat))
    return (
        norm_path,
        raw_text,
        anon_text,
        anon_header_path,
        file_stats,
        candidates,
        vault_entries,
    )
