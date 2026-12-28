# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Exécution parallèle en threads de l'extraction des documents sources."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
import threading
import time
from typing import Dict, List, Optional, Set
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.pipeline_pool_helpers import emit_live_stats


def _format_size_mb(file_path: str) -> str:
    """Retourne la taille lisible en Mo d'un fichier source."""
    try:
        size_mb: float = os.path.getsize(file_path) / (1024.0 * 1024.0)
        if size_mb >= 1.0:
            return f" ({size_mb:.0f} Mo)"
    except OSError:
        pass
    return ""


def _extract_single_with_notice(
    extractor: DocumentExtractionRunner,
    file_path: str,
    idx_hint: int,
    total_f: int,
    target_phones: Dict[str, str],
    allowed_emails: Set[str],
    already_ext: Set[str],
    sms_proc: Set[str],
    disc_p: Set[str],
    disc_e: Set[str],
) -> List[str]:
    """Annonce la lecture d'une archive/pièce avant de lancer l'extraction."""
    label: str = f"{os.path.basename(file_path)}{_format_size_mb(file_path)}"
    print(f"[{idx_hint}/{total_f}] Lecture en cours : {label}", flush=True)
    return extractor.process_single_file(
        file_path,
        target_phones,
        allowed_emails,
        already_ext,
        sms_proc,
        disc_p,
        disc_e,
    )


def _emit_extraction_live_counter(
    anonymizer: Optional[DocumentAnonymizationRunner], total_gen: int
) -> None:
    """Actualise en direct le compteur des documents traités."""
    if anonymizer is not None:
        emit_live_stats(anonymizer, extracted_override=total_gen)
        return
    stats_empty: Dict[str, int] = {
        "docs": total_gen,
        "names": 0,
        "coords": 0,
        "ids": 0,
        "locs": 0,
    }
    print(f"[STATS_LIVE] {json.dumps(stats_empty)}", flush=True)


def extract_sources_parallel(
    config: PipelineConfig,
    extractor: DocumentExtractionRunner,
    target_phones: Dict[str, str],
    allowed_emails: Set[str],
    already_ext: Set[str],
    sms_proc: Set[str],
    disc_p: Set[str],
    disc_e: Set[str],
    stop_event: threading.Event,
    anonymizer: Optional[DocumentAnonymizationRunner] = None,
) -> int:
    """Exécute l'extraction parallèle et retourne le nombre de pièces écrites."""
    workers: int = extractor.get_worker_count()
    executor = ThreadPoolExecutor(max_workers=workers)
    total_gen: int = 0
    try:
        files: List[str] = extractor.collect_source_files(already_extracted=already_ext)
        total_f: int = len(files)
        print(f"Inventaire : {total_f} fichier(s) ({workers} thread(s)).", flush=True)
        futs = {
            executor.submit(
                _extract_single_with_notice,
                extractor,
                fp,
                idx_pos,
                total_f,
                target_phones,
                allowed_emails,
                already_ext,
                sms_proc,
                disc_p,
                disc_e,
            ): fp
            for idx_pos, fp in enumerate(files, start=1)
        }
        pending = set(futs.keys())
        while pending:
            done_b = [f for f in list(pending) if f.done()]
            if not done_b:
                time.sleep(0.1)
                continue
            for f in done_b:
                pending.remove(f)
                added_docs: int = len(f.result())
                total_gen += added_docs
                idx: int = total_f - len(pending)
                print(
                    f"[{idx}/{total_f}] Extrait : {os.path.basename(futs[f])} "
                    f"(+{added_docs} pièce(s), total {total_gen})",
                    flush=True,
                )
                _emit_extraction_live_counter(anonymizer, total_gen)
        executor.shutdown(wait=True)
    except KeyboardInterrupt:
        stop_event.set()
        executor.shutdown(wait=False, cancel_futures=True)
        extractor.save_tracking_set(config.extraction_tracking_file, already_ext)
        raise
    return total_gen
