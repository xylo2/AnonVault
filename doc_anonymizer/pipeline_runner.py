# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Orchestrateur principal d'extraction et d'anonymisation de documents."""

import os
import shutil
import threading
import time
from typing import List, Optional, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.discovered_chats_builder import DiscoveredChatContactsBuilder
from doc_anonymizer.discovered_contacts_builder import (
    DiscoveredEmailContactsBuilder,
)
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.pipeline_phases_helper import (
    run_extraction_phase,
    run_sequential_anonymization,
)
from doc_anonymizer.pipeline_pool_helpers import (
    commit_parallel_worker_item,
    emit_live_stats,
    register_extracted_mapping,
    run_mp_anonymization_pool,
    run_optional_pdf_redaction,
    save_extraction_dashboard_state,
)
from desktop_app_kit.power_manager import SystemSleepInhibitor


class DocAnonymizerPipelineRunner:
    """Orchestre les phases d'extraction, d'anonymisation et de seconde passe."""

    def __init__(
        self,
        config: PipelineConfig,
        prevent_sleep: bool = True,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        """Initialise la configuration et le mode d'exécution du pipeline."""
        self.config: PipelineConfig = config
        self.prevent_sleep: bool = prevent_sleep
        self.stop_event: threading.Event = stop_event or threading.Event()

    @property
    def cfg(self) -> PipelineConfig:
        """Retourne l'instance PipelineConfig active."""
        return self.config

    def _emit_live_stats(
        self,
        anonymizer: DocumentAnonymizationRunner,
        extracted_override: int = 0,
    ) -> None:
        """Émet la ligne JSON [STATS_LIVE] vers l'interface graphique."""
        emit_live_stats(anonymizer, extracted_override=int(extracted_override or 0))

    def _save_extraction_dashboard_state(
        self, skipped_zips: List[str], extracted_count: int
    ) -> None:
        """Persiste les statistiques d'extraction pour le tableau de bord."""
        save_extraction_dashboard_state(self.config, skipped_zips, extracted_count)

    def _run_optional_pdf_redaction(self) -> None:
        """Exécute le caviardage PDF irréversible si l'option est activée."""
        run_optional_pdf_redaction(self.config)

    def _commit_parallel_worker_item(
        self, anonymizer: DocumentAnonymizationRunner, item: Tuple
    ) -> None:
        """Intègre le résultat d'un worker parallèle dans le lot courant."""
        commit_parallel_worker_item(anonymizer, item)

    def _collect_pending_transcriptions(
        self, anonymizer: DocumentAnonymizationRunner
    ) -> List[str]:
        """Liste les fichiers extraits pas encore anonymisés."""
        pending: List[str] = list()
        if not os.path.isdir(self.config.transcriptions_dir):
            return pending
        for root_p, _, files in os.walk(self.config.transcriptions_dir):
            for fn in sorted(files):
                if (
                    fn.startswith(".")
                    or fn in {"rapport_extraction.txt", "extraction_report.txt"}
                    or not fn.lower().endswith(".txt")
                ):
                    continue
                full_p: str = os.path.normpath(os.path.join(root_p, fn))
                if full_p not in anonymizer.audit.already_processed:
                    pending.append(full_p)
        return pending

    def _anonymize_pending_transcriptions(
        self, anonymizer: DocumentAnonymizationRunner
    ) -> int:
        """Anonymise les transcriptions en attente (multi-processus ou série)."""
        pending_files: List[str] = self._collect_pending_transcriptions(anonymizer)
        total_pending: int = len(pending_files)
        if total_pending == 0:
            return 0
        cpu_workers: int = min(8, max(1, os.cpu_count() or 2), total_pending)
        use_mp: bool = (
            total_pending >= 4
            and not getattr(self.config, "numbered_placeholders", False)
            and os.path.isfile(self.config.config_path)
            and self.config.extraction_workers != 1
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
        return run_sequential_anonymization(
            pending_files, anonymizer, self.stop_event, self._emit_live_stats
        )

    def _reset_results_for_second_pass(self) -> None:
        """Purge les lots et l'état d'avancement avant la seconde passe."""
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
        self, skipped_zips: Optional[List[str]] = None
    ) -> None:
        """Indexe les identités découvertes et ré-anonymise si nécessaire."""
        added_emails, total_emails = DiscoveredEmailContactsBuilder(
            self.config
        ).build_or_update()
        added_chats, total_chats = DiscoveredChatContactsBuilder(
            self.config
        ).build_or_update()
        if added_emails <= 0 and added_chats <= 0:
            return
        pass_start: float = time.time()
        print(
            f"\n=== SECONDE PASSE === +{added_emails} mails ({total_emails}), "
            f"+{added_chats} chats ({total_chats}).",
            flush=True,
        )
        self._reset_results_for_second_pass()
        anonymizer = DocumentAnonymizationRunner(self.config)
        if not anonymizer.initialize():
            return
        self._emit_live_stats(anonymizer)
        self._anonymize_pending_transcriptions(anonymizer)
        anonymizer.set_skipped_zips(skipped_zips or list())
        anonymizer.finalize(pass_start)
        self._emit_live_stats(anonymizer)

    def _register_extracted_mapping(self) -> None:
        """Enregistre le mappage source -> extraction sans anonymisation."""
        register_extracted_mapping(self.config)

    def run_extract_only(self, force_ocr_and_audio: bool = True) -> int:
        """Extrait uniquement les pièces en texte clair (Mode Avocat)."""
        start_time: float = time.perf_counter()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            extractor = DocumentExtractionRunner(
                self.config,
                stop_event=self.stop_event,
                enable_ocr=True if force_ocr_and_audio else None,
                enable_audio=True if force_ocr_and_audio else None,
            )
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            total_gen: int = run_extraction_phase(
                self.config,
                extractor,
                target_phones,
                allowed_emails,
                self.stop_event,
            )
            self._register_extracted_mapping()
            self._save_extraction_dashboard_state(
                extractor.skipped_zip_files, total_gen
            )
        dur: str = SharedCoreUtils.format_duration(time.perf_counter() - start_time)
        print(f"\nExtraction nominative terminée en {dur}.", flush=True)
        return total_gen

    def run_anonymize_only(self, reset_results: bool = False) -> None:
        """Ré-anonymise uniquement depuis les transcriptions déjà extraites."""
        start_time: float = time.perf_counter()
        wall_start: float = time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            if reset_results:
                self._reset_results_for_second_pass()
            anonymizer = DocumentAnonymizationRunner(self.config)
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
        dur: str = SharedCoreUtils.format_duration(time.perf_counter() - start_time)
        print(f"\nAnonymisation terminée en {dur}.", flush=True)

    def run_all(self) -> None:
        """Exécute le pipeline complet d'extraction et d'anonymisation."""
        start_time: float = time.perf_counter()
        wall_start: float = time.time()
        self.stop_event.clear()
        with SystemSleepInhibitor(enabled=self.prevent_sleep):
            extractor = DocumentExtractionRunner(
                self.config, stop_event=self.stop_event
            )
            anonymizer = DocumentAnonymizationRunner(self.config)
            if not anonymizer.initialize():
                return
            target_phones, allowed_emails = extractor.load_all_filter_contacts()
            if target_phones is None or allowed_emails is None:
                return
            os.makedirs(self.config.results_dir, exist_ok=True)
            self._emit_live_stats(anonymizer)
            run_extraction_phase(
                self.config,
                extractor,
                target_phones,
                allowed_emails,
                self.stop_event,
                anonymizer=anonymizer,
            )
            self._anonymize_pending_transcriptions(anonymizer)
            anonymizer.set_skipped_zips(extractor.skipped_zip_files)
            anonymizer.finalize(wall_start)
            self._emit_live_stats(anonymizer)
            self._run_second_pass_with_discovered_emails(
                skipped_zips=extractor.skipped_zip_files
            )
            self._run_optional_pdf_redaction()
        dur: str = SharedCoreUtils.format_duration(time.perf_counter() - start_time)
        print(f"\nPipeline parallèle terminé en {dur}.", flush=True)
