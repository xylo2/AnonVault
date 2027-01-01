# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Exécution parallèle en threads de l'extraction des documents sources."""

from concurrent.futures import Future, ThreadPoolExecutor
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


def _emit_slots_snapshot(slot_ctx: dict) -> None:
    """Émet l'état instantané des emplacements fixes par thread actif."""
    snap: Dict[str, str] = {
        str(k): v for k, v in sorted(slot_ctx["slots"].items()) if v
    }
    print(f"[WORKER_SLOTS] {json.dumps(snap, ensure_ascii=False)}", flush=True)


def _alloc_worker_slot(slot_ctx: dict) -> int:
    """Alloue le premier emplacement libre pour le thread courant."""
    with slot_ctx["lock"]:
        for idx in range(slot_ctx["max_workers"]):
            if idx not in slot_ctx["busy"]:
                slot_ctx["busy"].add(idx)
                return idx
    return 0


def _extract_single_with_notice(
    extractor: DocumentExtractionRunner,
    file_path: str,
    idx_hint: int,
    total_f: int,
    slot_ctx: dict,
    target_phones: Dict[str, str],
    allowed_emails: Set[str],
    already_ext: Set[str],
    sms_proc: Set[str],
    disc_p: Set[str],
    disc_e: Set[str],
) -> List[str]:
    """Annonce la lecture sur un emplacement fixe de thread avant extraction."""
    slot_idx: int = _alloc_worker_slot(slot_ctx)
    label: str = f"{os.path.basename(file_path)}{_format_size_mb(file_path)}"
    with slot_ctx["lock"]:
        slot_ctx["slots"][slot_idx] = (
            f"[Thread {slot_idx + 1}] ({idx_hint}/{total_f}) {label}"
        )
        _emit_slots_snapshot(slot_ctx)
    print(f"[{idx_hint}/{total_f}] Lecture en cours : {label}", flush=True)

    def _on_inner_detail(detail_txt: str) -> None:
        """Met à jour l'avancement interne d'un gros fichier sur son slot."""
        with slot_ctx["lock"]:
            slot_ctx["slots"][slot_idx] = (
                f"[Thread {slot_idx + 1}] ({idx_hint}/{total_f}) {detail_txt}"
            )
            _emit_slots_snapshot(slot_ctx)

    extractor.set_thread_progress_hook(_on_inner_detail)
    try:
        return extractor.process_single_file(
            file_path,
            target_phones,
            allowed_emails,
            already_ext,
            sms_proc,
            disc_p,
            disc_e,
        )
    finally:
        extractor.set_thread_progress_hook(None)
        with slot_ctx["lock"]:
            slot_ctx["slots"][slot_idx] = (
                f"[Thread {slot_idx + 1}] Travaux terminés sur cette partie"
            )
            slot_ctx["busy"].discard(slot_idx)
            _emit_slots_snapshot(slot_ctx)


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


def _drain_extraction_futures(
    futs: Dict[Future, str],
    total_f: int,
    anonymizer: Optional[DocumentAnonymizationRunner],
) -> int:
    """Collecte les résultats au fil de l'eau et retourne le total de pièces."""
    total_gen: int = 0
    pending: Set[Future] = set(futs.keys())
    while pending:
        done_b = [f for f in list(pending) if f.done()]
        if not done_b:
            time.sleep(0.1)
            continue
        for fut in done_b:
            pending.remove(fut)
            added_docs: int = len(fut.result())
            total_gen += added_docs
            idx: int = total_f - len(pending)
            print(
                f"[{idx}/{total_f}] Extrait : {os.path.basename(futs[fut])} "
                f"(+{added_docs} pièce(s), total {total_gen})",
                flush=True,
            )
            _emit_extraction_live_counter(anonymizer, total_gen)
    return total_gen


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
    workers: int = min(4, max(1, extractor.get_worker_count()))
    executor = ThreadPoolExecutor(max_workers=workers)
    slot_ctx = {
        "lock": threading.Lock(),
        "busy": set(),
        "slots": {},
        "max_workers": workers,
    }
    try:
        files: List[str] = extractor.collect_source_files(already_extracted=already_ext)
        total_f: int = len(files)
        print(f"Inventaire : {total_f} fichier(s) ({workers} thread(s)).", flush=True)
        futs: Dict[Future, str] = {
            executor.submit(
                _extract_single_with_notice,
                extractor,
                fp,
                idx_pos,
                total_f,
                slot_ctx,
                target_phones,
                allowed_emails,
                already_ext,
                sms_proc,
                disc_p,
                disc_e,
            ): fp
            for idx_pos, fp in enumerate(files, start=1)
        }
        total_gen: int = _drain_extraction_futures(futs, total_f, anonymizer)
        executor.shutdown(wait=True)
        print(f"[WORKER_SLOTS] {json.dumps({})}", flush=True)
    except KeyboardInterrupt:
        stop_event.set()
        executor.shutdown(wait=False, cancel_futures=True)
        extractor.save_tracking_set(config.extraction_tracking_file, already_ext)
        raise
    return total_gen
