# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Primitives d'exécution parallèle et d'état pour DocAnonymizerPipelineRunner."""

from concurrent.futures import (
    FIRST_COMPLETED,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    wait,
)
import json
import multiprocessing
import os
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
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


def run_mp_anonymization_pool(
    config: PipelineConfig,
    anonymizer: DocumentAnonymizationRunner,
    pending_files: List[str],
    cpu_workers: int,
    stop_event: threading.Event,
    on_stats: Callable[[DocumentAnonymizationRunner], None],
) -> int:
    """Exécute le masquage en parallèle sur un pool de processus."""
    total_pending: int = len(pending_files)
    processed_count: int = 0
    pool = ProcessPoolExecutor(
        max_workers=cpu_workers,
        mp_context=multiprocessing.get_context("spawn"),
        initializer=init_anon_worker,
        initargs=(config.config_path, anonymizer.manual_only),
    )
    try:
        fut_map = {
            pool.submit(process_transcription_in_worker, fp): fp for fp in pending_files
        }
        pending_futs = set(fut_map.keys())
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
    finally:
        for proc in getattr(pool, "_processes", {}).values():
            try:
                proc.terminate()
            except Exception:
                pass
        pool.shutdown(wait=False, cancel_futures=True)
    return processed_count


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
