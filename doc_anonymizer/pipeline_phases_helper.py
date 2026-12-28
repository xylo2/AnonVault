# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Exécution des phases d'extraction et de finalisation du pipeline."""

import os
import threading
from typing import Optional, Set
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.filtered_exports_builder import FilteredExportsBuilder
from doc_anonymizer.pipeline_pool_helpers import extract_sources_parallel


def run_extraction_phase(
    config: PipelineConfig,
    extractor: DocumentExtractionRunner,
    target_phones: dict,
    allowed_emails: Set[str],
    stop_event: threading.Event,
    anonymizer: Optional[DocumentAnonymizationRunner] = None,
) -> int:
    """Exécute la collecte, l'extraction parallèle et la sauvegarde du suivi."""
    os.makedirs(config.transcriptions_dir, exist_ok=True)
    already_ext: Set[str] = extractor.load_tracking_set(config.extraction_tracking_file)
    sms_proc: Set[str] = extractor.load_tracking_set(config.sms_tracking_file)
    disc_p, disc_e = set(), set()
    try:
        total_gen: int = extract_sources_parallel(
            config,
            extractor,
            target_phones,
            allowed_emails,
            already_ext,
            sms_proc,
            disc_p,
            disc_e,
            stop_event,
            anonymizer=anonymizer,
        )
    except KeyboardInterrupt:
        stop_event.set()
        _flush_tracking(extractor, already_ext, sms_proc, disc_p, disc_e, anonymizer)
        os._exit(130)
    _flush_tracking(extractor, already_ext, sms_proc, disc_p, disc_e, None)
    FilteredExportsBuilder(config).regenerate_all()
    return total_gen


def _flush_tracking(
    extractor: DocumentExtractionRunner,
    already_ext: Set[str],
    sms_proc: Set[str],
    disc_p: Set[str],
    disc_e: Set[str],
    anonymizer: Optional[DocumentAnonymizationRunner],
) -> None:
    """Sauvegarde les états d'avancement d'extraction et vide le lot courant."""
    extractor.save_tracking_set(extractor.cfg.extraction_tracking_file, already_ext)
    extractor.save_tracking_set(extractor.cfg.sms_tracking_file, sms_proc)
    extractor.finalize_reports(disc_p, disc_e)
    if anonymizer is not None:
        anonymizer.flush_batch()


def run_sequential_anonymization(
    pending_files: list,
    anonymizer: DocumentAnonymizationRunner,
    stop_event: threading.Event,
    emit_stats_fn,
) -> int:
    """Anonymise séquentiellement une liste de transcriptions."""
    total_pending: int = len(pending_files)
    processed_count: int = 0
    for idx, trans_path in enumerate(pending_files, start=1):
        if stop_event.is_set():
            break
        print(
            f"    [Anonymisation {idx}/{total_pending}] {os.path.basename(trans_path)}",
            flush=True,
        )
        if anonymizer.anonymize_single_file(trans_path):
            processed_count += 1
        emit_stats_fn(anonymizer)
    return processed_count
