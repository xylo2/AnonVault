# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Ordonnanceur parallèle d'extraction et d'anonymisation multi-processus."""

import os
import shutil
import threading
import time
from typing import Dict, List, Optional, Set, Tuple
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
from doc_anonymizer.pipeline_pool_helpers import (
    commit_parallel_worker_item,
    emit_live_stats,
    extract_sources_parallel,
    register_extracted_mapping,
    run_mp_anonymization_pool,
    run_optional_pdf_redaction,
    save_extraction_dashboard_state,
)
from doc_anonymizer.power_manager import SystemSleepInhibitor


class DocAnonymizerPipelineRunner:
    """Ordonnanceur parallèle d'extraction et d'anonymisation multi-cœurs."""

    def __init__(
        self,
        config: Optional[PipelineConfig] = None,
        prevent_sleep: bool = True,
        *,
        cfg: Optional[PipelineConfig] = None,
    ) -> None:
        """Initialise l'ordonnanceur avec la configuration et la veille."""
        resolved_cfg: Optional[PipelineConfig] = config if config is not None else cfg
        if resolved_cfg is None:
            raise ValueError("Une instance de PipelineConfig est requise.")
        self.config: PipelineConfig = resolved_cfg
        self.prevent_sleep: bool = prevent_sleep
        self.stop_event: threading.Event = threading.Event()

    @property
    def cfg(self) -> PipelineConfig:
        """Alias de compatibilité vers la configuration active."""
        return self.config

    @staticmethod
    def _emit_live_stats(
        anonymizer: DocumentAnonymizationRunner, extracted_override: int = 0
    ) -> None:
        """Émet les compteurs de protection en direct sur stdout."""
        emit_live_stats(anonymizer, extracted_override=extracted_override)

    def _save_extraction_dashboard_state(
        self, skipped_zips: List[str], extracted_count: int
    ) -> None:
        """Enregistre le bilan d'extraction pour l'interface graphique."""
        save_extraction_dashboard_state(self.config, skipped_zips, extracted_count)

    def _run_optional_pdf_redaction(self) -> None:
        """Exécute le caviardage PDF visuel si l'option est activée."""
        run_optional_pdf_redaction(self.config)

    @staticmethod
    def _commit_parallel_worker_item(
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
        commit_parallel_worker_item(anonymizer, item)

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
                full_trans: str = os.path.normpath(os.path.join(root_path, file_name))
                if full_trans not in anonymizer.audit.already_processed:
                    pending_files.append(full_trans)
        return pending_files

    def _anonymize_pending_transcriptions(
        self, anonymizer: DocumentAnonymizationRunner
    ) -> int:
        """Anonymise les transcriptions en parallèle multi-cœurs ou en séquence."""
        pending_files: List[str] = self._collect_pending_transcriptions(anonymizer)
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
            f"Anonymisation : {total_pending} transcription(s) "
            f"({cpu_workers if use_mp else 1} cœur(s))...",
            flush=True,
        )
        if use_mp:
            return run_mp_anonymization_pool(
                self.config,
                anonymizer,
                pending_files,
                cpu_workers,
                self.stop_event,
                self._emit_live_stats,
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
        added_emails, total_emails = DiscoveredEmailContactsBuilder(
            self.config
        ).build_or_update()
        added_chats, total_chats = DiscoveredChatContactsBuilder(
            self.config
        ).build_or_update()
        if added_emails <= 0 and added_chats <= 0:
            return False
        pass_start: float = time.time()
        print(
            (
                f"\n=== SECONDE PASSE === +{added_emails} mails ({total_emails}),"
                f" +{added_chats} chats ({total_chats})."
            ),  # fmt: skip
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
        register_extracted_mapping(self.config)

    def run_extract_only(self, force_ocr_and_audio: bool = True) -> int:
        """Extrait et classe chronologiquement les documents nominatifs."""
        start_time: float = time.perf_counter()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            extractor = DocumentExtractionRunner(
                config=self.config,
                stop_event=self.stop_event,
                enable_ocr=True if force_ocr_and_audio else None,
                enable_audio=True if force_ocr_and_audio else None,
            )
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            os.makedirs(self.config.transcriptions_dir, exist_ok=True)
            already_ext: Set[str] = extractor.load_tracking_set(
                self.config.extraction_tracking_file
            )
            sms_proc: Set[str] = extractor.load_tracking_set(
                self.config.sms_tracking_file
            )
            disc_p, disc_e = set(), set()
            try:
                total_gen: int = extract_sources_parallel(
                    self.config,
                    extractor,
                    target_phones,
                    allowed_emails,
                    already_ext,
                    sms_proc,
                    disc_p,
                    disc_e,
                    self.stop_event,
                )
            except KeyboardInterrupt:
                os._exit(130)
            extractor.save_tracking_set(
                self.config.extraction_tracking_file, already_ext
            )
            extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
            extractor.finalize_reports(disc_p, disc_e)
            FilteredExportsBuilder(self.config).regenerate_all()
            self._register_extracted_mapping()
            self._save_extraction_dashboard_state(
                extractor.skipped_zip_files, total_gen
            )
        print(
            (
                "\nExtraction nominative terminée en"
                f" {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}."
            ),  # fmt: skip
            flush=True,
        )
        return total_gen

    def run_anonymize_only(self, reset_results: bool = False) -> None:
        """Exécute uniquement l'anonymisation complète depuis transcriptions/."""
        start_time, wall_start = time.perf_counter(), time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            if reset_results:
                self._reset_results_for_second_pass()
            anonymizer = DocumentAnonymizationRunner(config=self.config)
            if not anonymizer.initialize():
                return
            os.makedirs(self.config.results_dir, exist_ok=True)
            try:
                self._emit_live_stats(anonymizer)
                if (
                    self._anonymize_pending_transcriptions(anonymizer) == 0
                    and anonymizer.processed_in_session == 0
                ):
                    anonymizer.audit.write_report()
                else:
                    anonymizer.finalize(wall_start)
                self._emit_live_stats(anonymizer)
                self._run_second_pass_with_discovered_emails()
                self._run_optional_pdf_redaction()
            except KeyboardInterrupt:
                self.stop_event.set()
                anonymizer.flush_batch()
                os._exit(130)
        print(
            (
                "\nAnonymisation terminée en"
                f" {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}."
            ),  # fmt: skip
            flush=True,
        )

    def run_all(self) -> None:
        """Exécute l'extraction parallèle puis l'anonymisation multi-cœurs."""
        start_time, wall_start = time.perf_counter(), time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            extractor = DocumentExtractionRunner(
                config=self.config, stop_event=self.stop_event
            )
            anonymizer = DocumentAnonymizationRunner(config=self.config)
            if not anonymizer.initialize():
                return
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            if target_phones is None or allowed_emails is None:
                return
            os.makedirs(self.config.transcriptions_dir, exist_ok=True)
            os.makedirs(self.config.results_dir, exist_ok=True)
            already_ext: Set[str] = extractor.load_tracking_set(
                self.config.extraction_tracking_file
            )
            sms_proc: Set[str] = extractor.load_tracking_set(
                self.config.sms_tracking_file
            )
            disc_p, disc_e = set(), set()
            try:
                self._emit_live_stats(anonymizer)
                extract_sources_parallel(
                    self.config,
                    extractor,
                    target_phones,
                    allowed_emails,
                    already_ext,
                    sms_proc,
                    disc_p,
                    disc_e,
                    self.stop_event,
                    anonymizer=anonymizer,
                )
                extractor.save_tracking_set(
                    self.config.extraction_tracking_file, already_ext
                )
                extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
                extractor.finalize_reports(disc_p, disc_e)
                FilteredExportsBuilder(self.config).regenerate_all()
                self._anonymize_pending_transcriptions(anonymizer)
                anonymizer.set_skipped_zips(extractor.skipped_zip_files)
                anonymizer.finalize(wall_start)
                self._emit_live_stats(anonymizer)
                self._run_second_pass_with_discovered_emails(
                    skipped_zips=extractor.skipped_zip_files
                )
                self._run_optional_pdf_redaction()
            except KeyboardInterrupt:
                self.stop_event.set()
                extractor.save_tracking_set(
                    self.config.extraction_tracking_file, already_ext
                )
                extractor.save_tracking_set(self.config.sms_tracking_file, sms_proc)
                extractor.finalize_reports(disc_p, disc_e)
                anonymizer.flush_batch()
                os._exit(130)
        print(
            (
                "\nPipeline parallèle terminé en"
                f" {SharedCoreUtils.format_duration(time.perf_counter() - start_time)}."
            ),  # fmt: skip
            flush=True,
        )
