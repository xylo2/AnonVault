# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Primitives d'exécution parallèle et d'état pour DocAnonymizerPipelineRunner."""

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
import json
import multiprocessing
import os
import threading
from typing import Any, Callable, Dict, List, Set, Tuple
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.parallel_anon_worker import (
    init_anon_worker,
    process_transcription_in_worker,
)
from doc_anonymizer.pdf_visual_redactor import PdfVisualRedactor
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from doc_anonymizer.text_utils import DocumentTextUtils


def emit_live_stats(
    anonymizer: DocumentAnonymizationRunner, extracted_override: int = 0
) -> None:
    """Émet les compteurs de protection en direct sur stdout."""
    st = anonymizer.audit.stats
    docs_val: int = max(int(st.get("documents_traites", 0)), int(extracted_override))
    payload: Dict[str, int] = {
        "docs": docs_val,
        "names": int(st.get("noms_masques", 0)),
        "coords": int(st.get("coordonnees_masquees", 0)),
        "ids": int(st.get("identifiants_masques", 0)),
        "locs": int(st.get("lieux_dates_masques", 0)),
    }
    print(f"[STATS_LIVE] {json.dumps(payload)}", flush=True)


def save_extraction_dashboard_state(
    config: PipelineConfig, skipped_zips: List[str], extracted_count: int
) -> None:
    """Enregistre le bilan d'extraction pour l'interface graphique."""
    os.makedirs(config.results_dir, exist_ok=True)
    payload: Dict[str, Any] = {}
    if os.path.exists(config.resume_state_file):
        try:
            with open(config.resume_state_file, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
        except Exception:
            payload = {}
    stats: Dict[str, Any] = payload.get("stats_anonymisation", {})
    stats["documents_extraits"] = int(extracted_count)
    stats["zip_ignores"] = list(skipped_zips)
    payload["stats_anonymisation"] = stats
    DocumentTextUtils.atomic_write_text(
        config.resume_state_file,
        json.dumps(payload, ensure_ascii=False, indent=2),
    )


def run_optional_pdf_redaction(config: PipelineConfig) -> None:
    """Exécute le caviardage PDF visuel si l'option est activée."""
    if not getattr(config, "visual_pdf_redaction", False):
        return
    nb_pdfs, nb_zones, out_dir = PdfVisualRedactor(config).redact_all_pdfs()
    if nb_pdfs > 0:
        print(
            f"[CAVIARDAGE PDF] {nb_pdfs} PDF caviardé(s) "
            f"({nb_zones} zone(s) masquée(s)) dans '{out_dir}'.",
            flush=True,
        )


def register_extracted_mapping(config: PipelineConfig) -> None:
    """Met à jour source_files_mapping.json depuis transcriptions_dir."""
    mapper = SourceMappingManager(config)
    mapper.load()
    for root_p, _, txts in os.walk(config.transcriptions_dir):
        for fn in sorted(txts):
            if (
                fn.startswith(".")
                or not fn.lower().endswith(".txt")
                or fn in {"rapport_extraction.txt", "extraction_report.txt"}
            ):
                continue
            full_t: str = os.path.normpath(os.path.join(root_p, fn))
            try:
                with open(full_t, "r", encoding="utf-8", errors="ignore") as f_t:
                    mapper.register_entry(full_t, full_t, f_t.read())
            except OSError:
                pass
    mapper.save()


def commit_parallel_worker_item(
    anonymizer: DocumentAnonymizationRunner,
    item: Tuple[
        str,
        str,
        str,
        str,
        Dict[str, int],
        List[str],
        List[Tuple[str, str, str]],
    ],
) -> None:
    """Intègre le résultat d'un worker dans les lots, l'audit et le coffre."""
    norm_p, raw_txt, anon_txt, anon_hdr, f_stats, cands, v_entries = item
    for tok, orig_v, cat in v_entries:
        anonymizer.vault.record_mapping(tok, orig_v, cat)
    for cand in cands:
        norm_id, _ = anonymizer.audit._canonicalize_key(cand)
        anonymizer.audit.pair_counter[norm_id] += 1
        anonymizer.audit.files_by_name[norm_id].add(norm_p)
    anonymizer._commit_anonymized_result((norm_p, raw_txt, anon_txt, anon_hdr, f_stats))


def _emit_anon_worker_slots(
    pending_futs: Set[Any],
    fut_to_slot: Dict[Any, Tuple[int, str]],
    max_workers: int,
) -> None:
    """Émet l'état ordonné des workers d'anonymisation en direct."""
    active_by_slot: Dict[int, str] = {}
    for fut in pending_futs:
        slot_idx, fname = fut_to_slot[fut]
        active_by_slot[slot_idx] = f"[Thread {slot_idx + 1}] Anonymisation {fname}"
    snap: Dict[str, str] = {}
    for idx in range(max_workers):
        snap[str(idx)] = active_by_slot.get(
            idx, f"[Thread {idx + 1}] Travaux terminés sur cette partie"
        )
    print(f"[WORKER_SLOTS] {json.dumps(snap, ensure_ascii=False)}", flush=True)


def _drain_anon_futures(
    anonymizer: DocumentAnonymizationRunner,
    fut_map: Dict[Any, str],
    fut_to_slot: Dict[Any, Tuple[int, str]],
    workers: int,
    stop_event: threading.Event,
    on_stats: Callable[[DocumentAnonymizationRunner], None],
) -> int:
    """Collecte les résultats des workers d'anonymisation au fil de l'eau."""
    total_pending: int = len(fut_map)
    processed_count: int = 0
    pending_futs = set(fut_map.keys())
    _emit_anon_worker_slots(pending_futs, fut_to_slot, workers)
    while pending_futs and not stop_event.is_set():
        done_b, pending_futs = wait(
            pending_futs, timeout=0.2, return_when=FIRST_COMPLETED
        )
        for fut in done_b:
            idx: int = total_pending - len(pending_futs)
            print(
                f"    [Anonymisation {idx}/{total_pending}] "
                f"{os.path.basename(fut_map[fut])}",
                flush=True,
            )
            res_item = fut.result()
            if res_item is not None:
                commit_parallel_worker_item(anonymizer, res_item)
                processed_count += 1
            on_stats(anonymizer)
        if done_b:
            _emit_anon_worker_slots(pending_futs, fut_to_slot, workers)
    print(f"[WORKER_SLOTS] {json.dumps({})}", flush=True)
    return processed_count


def run_mp_anonymization_pool(
    config: PipelineConfig,
    anonymizer: DocumentAnonymizationRunner,
    pending_files: List[str],
    cpu_workers: int,
    stop_event: threading.Event,
    on_stats: Callable[[DocumentAnonymizationRunner], None],
) -> int:
    """Exécute le masquage en parallèle sur un pool de processus."""
    workers: int = max(1, min(4, int(cpu_workers)))
    pool = ProcessPoolExecutor(
        max_workers=workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=init_anon_worker,
        initargs=(config.config_path, anonymizer.manual_only),
    )
    try:
        fut_map = {
            pool.submit(process_transcription_in_worker, fp): fp for fp in pending_files
        }
        fut_to_slot: Dict[Any, Tuple[int, str]] = {}
        for i, (fut, fp) in enumerate(fut_map.items()):
            fut_to_slot[fut] = (i % workers, os.path.basename(fp))
        return _drain_anon_futures(
            anonymizer, fut_map, fut_to_slot, workers, stop_event, on_stats
        )
    finally:
        for proc in getattr(pool, "_processes", {}).values():
            try:
                proc.terminate()
            except Exception:
                pass
        pool.shutdown(wait=False, cancel_futures=True)


from doc_anonymizer.pipeline_extraction_pool import (  # noqa: E402
    extract_sources_parallel,
)

__all__ = [
    "commit_parallel_worker_item",
    "emit_live_stats",
    "extract_sources_parallel",
    "register_extracted_mapping",
    "run_mp_anonymization_pool",
    "run_optional_pdf_redaction",
    "save_extraction_dashboard_state",
]
