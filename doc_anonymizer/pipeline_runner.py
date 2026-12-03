# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Ordonnanceur parallèle d'extraction et d'anonymisation multi-processus."""

from concurrent.futures import (
    FIRST_COMPLETED,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    wait,
)
import json
import os
import shutil
import threading
import time
from typing import Any, Dict, List, Set, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.discovered_chats_builder import (
    DiscoveredChatContactsBuilder,
)
from doc_anonymizer.discovered_contacts_builder import (
    DiscoveredEmailContactsBuilder,
)
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.filtered_exports_builder import FilteredExportsBuilder
from doc_anonymizer.parallel_anon_worker import (
    init_anon_worker,
    process_transcription_in_worker,
)
from doc_anonymizer.pdf_visual_redactor import PdfVisualRedactor
from doc_anonymizer.power_manager import SystemSleepInhibitor
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from doc_anonymizer.text_utils import DocumentTextUtils


class DocAnonymizerPipelineRunner:
    """Ordonnanceur parallèle d'extraction et d'anonymisation multi-cœurs."""

    def __init__(
        self, config: PipelineConfig, prevent_sleep: bool = True
    ) -> None:
        """Initialise l'ordonnanceur avec la configuration et la veille."""
        self.config: PipelineConfig = config
        self.prevent_sleep: bool = prevent_sleep
        self.stop_event: threading.Event = threading.Event()
    @staticmethod
    def _emit_live_stats(
        anonymizer: DocumentAnonymizationRunner, extracted_override: int = 0
    ) -> None:
        """Émet les compteurs de protection en direct sur stdout."""
        st = anonymizer.audit.stats
        docs_val: int = max(
            int(st.get("documents_traites", 0)), int(extracted_override)
        )
        payload: Dict[str, int] = {
            "docs": docs_val,
            "names": int(st.get("noms_masques", 0)),
            "coords": int(st.get("coordonnees_masquees", 0)),
            "ids": int(st.get("identifiants_masques", 0)),
            "locs": int(st.get("lieux_dates_masques", 0)),
        }
        print(f"[STATS_LIVE] {json.dumps(payload)}", flush=True)

    def _save_extraction_dashboard_state(
        self, skipped_zips: List[str], extracted_count: int
    ) -> None:
        """Enregistre le bilan d'extraction pour l'interface graphique."""
        os.makedirs(self.config.results_dir, exist_ok=True)
        payload: Dict[str, Any] = {}
        if os.path.exists(self.config.resume_state_file):
            try:
                with open(
                    self.config.resume_state_file, "r", encoding="utf-8"
                ) as f_in:
                    payload = json.load(f_in)
            except Exception:
                payload = {}
        stats: Dict[str, Any] = payload.get("stats_anonymisation", {})
        stats["documents_extraits"] = int(extracted_count)
        stats["zip_ignores"] = list(skipped_zips)
        payload["stats_anonymisation"] = stats
        DocumentTextUtils.atomic_write_text(
            self.config.resume_state_file,
            json.dumps(payload, ensure_ascii=False, indent=2),
        )

    def _run_optional_pdf_redaction(self) -> None:
        """Exécute le caviardage PDF visuel si l'option est activée."""
        if not getattr(self.config, "visual_pdf_redaction", False):
            return
        nb_pdfs, nb_zones, out_dir = PdfVisualRedactor(
            self.config
        ).redact_all_pdfs()
        if nb_pdfs > 0:
            print(
                f"[CAVIARDAGE PDF] {nb_pdfs} PDF caviardé(s) "
                f"({nb_zones} zone(s) masquée(s)) dans '{out_dir}'.",
                flush=True,
            )
    @staticmethod
    def _commit_parallel_worker_item(
        anonymizer: DocumentAnonymizationRunner,
        item: Tuple[
            str, str, str, str, Dict[str, int],
            List[str], List[Tuple[str, str, str]],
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
        anonymizer._commit_anonymized_result(
            (norm_p, raw_txt, anon_txt, anon_hdr, f_stats)
        )

    def _collect_pending_transcriptions(
        self, anonymizer: DocumentAnonymizationRunner
    ) -> List[str]:
        """Liste les transcriptions en attente d'anonymisation."""
        trans_dir: str = self.config.transcriptions_dir
        if not os.path.isdir(trans_dir):
            return []
        pending_files: List[str] = []
        for root_path, _, existing_files in os.walk(trans_dir):
            for file_name in sorted(existing_files):
                if (
                    file_name in {"rapport_extraction.txt", "extraction_report.txt"}
                    or file_name.startswith(".")
                    or not file_name.lower().endswith(".txt")
                ):
                    continue
                full_trans: str = os.path.normpath(
                    os.path.join(root_path, file_name)
                )
                if full_trans not in anonymizer.audit.already_processed:
                    pending_files.append(full_trans)
        return pending_files
    def _run_mp_anonymization_pool(
        self,
        anonymizer: DocumentAnonymizationRunner,
        pending_files: List[str],
        cpu_workers: int,
    ) -> int:
        """Exécute le masquage en parallèle sur un pool de processus."""
        total_pending: int = len(pending_files)
        processed_count: int = 0
        pool = ProcessPoolExecutor(
            max_workers=cpu_workers,
            initializer=init_anon_worker,
            initargs=(self.config.config_path, anonymizer.manual_only),
        )
        try:
            fut_map = {
                pool.submit(process_transcription_in_worker, fp): fp
                for fp in pending_files
            }
            pending_futs = set(fut_map.keys())
            while pending_futs:
                if self.stop_event.is_set():
                    break
                done_b, pending_futs = wait(
                    pending_futs, timeout=0.2, return_when=FIRST_COMPLETED
                )
                for fut in done_b:
                    fp = fut_map[fut]
                    idx: int = total_pending - len(pending_futs)
                    print(
                        f"    [Anonymisation {idx}/{total_pending}] "
                        f"{os.path.basename(fp)}",
                        flush=True,
                    )
                    res_item = fut.result()
                    if res_item is not None:
                        self._commit_parallel_worker_item(anonymizer, res_item)
                        processed_count += 1
                    self._emit_live_stats(anonymizer)
        finally:
            for proc in getattr(pool, "_processes", {}).values():
                try:
                    proc.terminate()
                except Exception:
                    pass
            pool.shutdown(wait=False, cancel_futures=True)
        return processed_count
    def _anonymize_pending_transcriptions(
        self, anonymizer: DocumentAnonymizationRunner
    ) -> int:
        """Anonymise les transcriptions en parallèle multi-cœurs ou en séquence."""
        pending_files: List[str] = self._collect_pending_transcriptions(
            anonymizer
        )
        if not pending_files:
            return 0
        total_pending: int = len(pending_files)
        cpu_workers: int = min(8, max(1, os.cpu_count() or 2), total_pending)
        use_mp: bool = (
            total_pending >= 4
            and not getattr(self.config, "numbered_placeholders", False)
            and os.path.isfile(self.config.config_path)
        )
        print(
            f"Anonymisation : {total_pending} transcription(s) à traiter "
            f"({cpu_workers if use_mp else 1} cœur(s))...",
            flush=True,
        )
        if use_mp:
            return self._run_mp_anonymization_pool(
                anonymizer, pending_files, cpu_workers
            )
        processed_count: int = 0
        for idx, trans_path in enumerate(pending_files, start=1):
            if self.stop_event.is_set():
                break
            print(
                f"    [Anonymisation {idx}/{total_pending}] "
                f"{os.path.basename(trans_path)}",
                flush=True,
            )
            if anonymizer.anonymize_single_file(trans_path):
                processed_count += 1
            self._emit_live_stats(anonymizer)
        return processed_count
    def _reset_results_for_second_pass(self) -> None:
        """Nettoie les anciens lots et l'état JSON avant la seconde passe."""
        res_dir: str = self.config.results_dir
        if os.path.isdir(res_dir):
            for entry in os.listdir(res_dir):
                full_p: str = os.path.join(res_dir, entry)
                if os.path.isdir(full_p) and entry.startswith(("batch_", "lot_")):
                    shutil.rmtree(full_p, ignore_errors=True)
                elif os.path.isfile(full_p) and entry.endswith(".txt"):
                    try:
                        os.remove(full_p)
                    except OSError:
                        pass
        if os.path.exists(self.config.resume_state_file):
            os.remove(self.config.resume_state_file)

    def _run_second_pass_with_discovered_emails(
        self, skipped_zips: List[str] | None = None
    ) -> bool:
        """Génère les contacts découverts et relance l'anonymisation si besoin."""
        email_builder = DiscoveredEmailContactsBuilder(self.config)
        added_emails, total_emails = email_builder.build_or_update()
        chat_builder = DiscoveredChatContactsBuilder(self.config)
        added_chats, total_chats = chat_builder.build_or_update()
        if added_emails <= 0 and added_chats <= 0:
            return False
        pass_start: float = time.time()
        print(
            f"\n=== SECONDE PASSE D'ANONYMISATION ===\n"
            f"[CONTACTS E-MAILS DÉCOUVERTS] +{added_emails} règle(s) "
            f"(total : {total_emails}) dans '{self.config.discovered_contacts_file}'.\n"
            f"[CONTACTS CHATS DÉCOUVERTS]   +{added_chats} règle(s) "
            f"(total : {total_chats}) dans '{self.config.discovered_chats_file}'.\n"
            "Relance complète de l'anonymisation sur les transcriptions...",
            flush=True,
        )
        self._reset_results_for_second_pass()
        second_anonymizer = DocumentAnonymizationRunner(config=self.config)
        if not second_anonymizer.initialize():
            return False
        if skipped_zips:
            second_anonymizer.set_skipped_zips(skipped_zips)
        self._anonymize_pending_transcriptions(second_anonymizer)
        second_anonymizer.finalize(pass_start)
        self._emit_live_stats(second_anonymizer)
        return True
    def _register_extracted_mapping(self) -> None:
        """Met à jour source_files_mapping.json depuis transcriptions_dir."""
        mapper = SourceMappingManager(self.config)
        mapper.load()
        for root_p, _, txts in os.walk(self.config.transcriptions_dir):
            for fn in sorted(txts):
                if fn.startswith(".") or not fn.lower().endswith(".txt"):
                    continue
                if fn in {"rapport_extraction.txt", "extraction_report.txt"}:
                    continue
                full_t: str = os.path.normpath(os.path.join(root_p, fn))
                try:
                    with open(full_t, "r", encoding="utf-8", errors="ignore") as f_t:
                        raw_c: str = f_t.read()
                    mapper.register_entry(full_t, full_t, raw_c)
                except OSError:
                    pass
        mapper.save()

    def run_extract_only(self, force_ocr_and_audio: bool = True) -> int:
        """Extrait et classe chronologiquement les documents nominatifs."""
        start_time: float = time.perf_counter()
        self.stop_event.clear()
        if force_ocr_and_audio:
            self.config.enable_ocr = True
            self.config.enable_audio = True
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            print("=== PIPELINE DOC_ANONYMIZER (EXTRACTION NOMINATIVE AVOCAT) ===", flush=True)
            extractor = DocumentExtractionRunner(config=self.config, stop_event=self.stop_event)
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            os.makedirs(self.config.transcriptions_dir, exist_ok=True)
            already_ext: Set[str] = extractor.load_tracking_set(self.config.extraction_tracking_file)
            sms_proc: Set[str] = extractor.load_tracking_set(self.config.sms_tracking_file)
            disc_p: Set[str] = set()
            disc_e: Set[str] = set()
            workers: int = extractor.get_worker_count()
            executor = ThreadPoolExecutor(max_workers=workers)
            total_gen: int = 0
            try:
                files: List[str] = extractor.collect_source_files(already_extracted=already_ext)
                total_f: int = len(files)
                print(f"Inventaire : {total_f} fichier(s) source(s) ({workers} thread(s)).", flush=True)
                futs = {executor.submit(extractor.process_single_file, fp, target_phones, allowed_emails, already_ext, sms_proc, disc_p, disc_e): fp for fp in files}
                pending = set(futs.keys())
                while pending:
                    done_b = [f for f in list(pending) if f.done()]
                    if not done_b:
                        time.sleep(0.1)
                        continue
                    for f in done_b:
                        pending.remove(f)
                        total_gen += len(f.result())
                        idx: int = total_f - len(pending)
                        print(f"[{idx}/{total_f}] Extrait : {os.path.basename(futs[f])}", flush=True)
                        print(f"[STATS_LIVE] {json.dumps({'docs': total_gen, 'names': 0, 'coords': 0, 'ids': 0, 'locs': 0})}", flush=True)
                executor.shutdown(wait=True)
                extractor.save_tracking_set(self.config.extraction_tracking_file, already_ext)
                extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
                extractor.finalize_reports(disc_p, disc_e)
                FilteredExportsBuilder(self.config).regenerate_all()
                self._register_extracted_mapping()
                self._save_extraction_dashboard_state(extractor.skipped_zip_files, total_gen)
            except KeyboardInterrupt:
                self.stop_event.set()
                executor.shutdown(wait=False, cancel_futures=True)
                extractor.save_tracking_set(self.config.extraction_tracking_file, already_ext)
                os._exit(130)
        print(f"\nExtraction nominative terminée en {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}.", flush=True)
        return total_gen
    def run_anonymize_only(self, reset_results: bool = False) -> None:
        """Exécute uniquement l'anonymisation complète depuis transcriptions/."""
        start_time: float = time.perf_counter()
        wall_start: float = time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            print("=== PIPELINE DOC_ANONYMIZER (ANONYMISATION COMPLÈTE SEULE) ===", flush=True)
            if reset_results:
                print("[RESET] Suppression des anciens lots et de l'état d'anonymisation...", flush=True)
                self._reset_results_for_second_pass()
            anonymizer = DocumentAnonymizationRunner(config=self.config)
            if not anonymizer.initialize():
                print("[ERREUR] Échec de l'initialisation de l'anonymiseur. Arrêt.", flush=True)
                return
            os.makedirs(self.config.results_dir, exist_ok=True)
            try:
                self._emit_live_stats(anonymizer)
                processed: int = self._anonymize_pending_transcriptions(anonymizer)
                if processed == 0 and anonymizer.processed_in_session == 0:
                    anonymizer.audit.write_report()
                    print("[OK] Aucune nouvelle transcription à anonymiser.", flush=True)
                else:
                    anonymizer.finalize(wall_start)
                self._emit_live_stats(anonymizer)
                self._run_second_pass_with_discovered_emails()
                self._run_optional_pdf_redaction()
            except KeyboardInterrupt:
                self.stop_event.set()
                print("\n[INTERROMPU] Ctrl+C détecté : sauvegarde des lots déjà anonymisés...", flush=True)
                anonymizer.flush_batch()
                os._exit(130)
        print(f"\nAnonymisation complète terminée en {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}.", flush=True)

    def run_all(self) -> None:
        """Exécute l'extraction parallèle puis l'anonymisation multi-cœurs."""
        start_time: float = time.perf_counter()
        wall_start: float = time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            print("=== PIPELINE DOC_ANONYMIZER (EXTRACTION PUIS ANONYMISATION) ===", flush=True)
            extractor = DocumentExtractionRunner(config=self.config, stop_event=self.stop_event)
            anonymizer = DocumentAnonymizationRunner(config=self.config)
            if not anonymizer.initialize():
                print("[ERREUR] Échec de l'initialisation de l'anonymiseur. Arrêt.", flush=True)
                return
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            if target_phones is None or allowed_emails is None:
                print("[ERREUR] Impossible de charger les filtres de contacts. Arrêt.", flush=True)
                return
            os.makedirs(self.config.transcriptions_dir, exist_ok=True)
            os.makedirs(self.config.results_dir, exist_ok=True)
            already_ext: Set[str] = extractor.load_tracking_set(self.config.extraction_tracking_file)
            sms_proc: Set[str] = extractor.load_tracking_set(self.config.sms_tracking_file)
            disc_p: Set[str] = set()
            disc_e: Set[str] = set()
            workers: int = extractor.get_worker_count()
            executor = ThreadPoolExecutor(max_workers=workers)
            extracted_in_run: int = 0
            try:
                self._emit_live_stats(anonymizer)
                files: List[str] = extractor.collect_source_files(already_extracted=already_ext)
                total_f: int = len(files)
                print(f"Inventaire : {total_f} fichier(s) source(s) ({workers} thread(s)).", flush=True)
                futs = {executor.submit(extractor.process_single_file, fp, target_phones, allowed_emails, already_ext, sms_proc, disc_p, disc_e): fp for fp in files}
                pending = set(futs.keys())
                while pending:
                    done_b = [f for f in list(pending) if f.done()]
                    if not done_b:
                        time.sleep(0.1)
                        continue
                    for f in done_b:
                        pending.remove(f)
                        extracted_in_run += len(f.result())
                        idx: int = total_f - len(pending)
                        print(f"[{idx}/{total_f}] Extrait : {os.path.basename(futs[f])}", flush=True)
                        self._emit_live_stats(anonymizer, extracted_override=extracted_in_run)
                executor.shutdown(wait=True)
                extractor.save_tracking_set(self.config.extraction_tracking_file, already_ext)
                extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
                extractor.finalize_reports(disc_p, disc_e)
                FilteredExportsBuilder(self.config).regenerate_all()
                self._anonymize_pending_transcriptions(anonymizer)
                anonymizer.set_skipped_zips(extractor.skipped_zip_files)
                anonymizer.finalize(wall_start)
                self._emit_live_stats(anonymizer)
                self._run_second_pass_with_discovered_emails(skipped_zips=extractor.skipped_zip_files)
                self._run_optional_pdf_redaction()
            except KeyboardInterrupt:
                self.stop_event.set()
                executor.shutdown(wait=False, cancel_futures=True)
                print("\n[INTERROMPU] Ctrl+C détecté : sauvegarde des lots déjà anonymisés...", flush=True)
                extractor.save_tracking_set(self.config.extraction_tracking_file, already_ext)
                extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
                extractor.finalize_reports(disc_p, disc_e)
                anonymizer.flush_batch()
                os._exit(130)
        print(f"\nPipeline parallèle terminé en {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}.", flush=True)
