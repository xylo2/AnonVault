# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Orchestration parallèle de l'extraction multi-formats via DocumentExtractor."""

import os
import threading
import time
from typing import Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.comm_extractors import CommunicationExtractor
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import (
    DocumentExtractor,
    ExtractedDocument,
    create_document_extractor,
)
from doc_anonymizer.extraction_helpers import (
    ExtractionFilterLoader,
    ExtractionReportWriter,
)
from doc_anonymizer.extraction_writer import ExtractedDocumentWriter
from doc_anonymizer.text_utils import DocumentTextUtils

ProgressCallback = Callable[[int, int], None]


class DocumentExtractionRunner:
    """Exécute l'extraction multi-formats, SMS, chats et audio/vidéo."""

    MEDIA_EXTS: Set[str] = {
        ".mp3",
        ".wav",
        ".ogg",
        ".m4a",
        ".flac",
        ".aup3",
        ".mp4",
        ".avi",
        ".mov",
        ".mkv",
        ".webm",
    }
    CATEGORY_ALIASES: Dict[str, str] = ExtractedDocumentWriter.CATEGORY_ALIASES

    def __init__(
        self,
        config: Optional[PipelineConfig] = None,
        stop_event: Optional[threading.Event] = None,
        *,
        cfg: Optional[PipelineConfig] = None,
        enable_ocr: Optional[bool] = None,
        enable_audio: Optional[bool] = None,
    ) -> None:
        """Initialise l'extracteur avec la configuration du pipeline."""
        resolved_cfg: Optional[PipelineConfig] = config if config is not None else cfg
        if resolved_cfg is None:
            raise ValueError("Une instance de PipelineConfig est requise.")
        self.config: PipelineConfig = resolved_cfg
        if enable_ocr is not None:
            self.config.enable_ocr = bool(enable_ocr)
        if enable_audio is not None:
            self.config.enable_audio = bool(enable_audio)
        self.stop_event: threading.Event = stop_event or threading.Event()
        self.filter_loader: ExtractionFilterLoader = ExtractionFilterLoader(self.config)
        self.report_writer: ExtractionReportWriter = ExtractionReportWriter(self.config)
        self.doc_writer: ExtractedDocumentWriter = ExtractedDocumentWriter(self.config)
        self.doc_extractor: DocumentExtractor = create_document_extractor(
            enable_ocr=self.config.enable_ocr,
            main_character_token=self.config.main_character_name,
            stop_event=self.stop_event,
        )
        self.comm_extractor: CommunicationExtractor = CommunicationExtractor(
            config=self.config,
            doc_extractor=self.doc_extractor,
            stop_event=self.stop_event,
        )
        self.skipped_zip_files: List[str] = []
        self.duplicate_source_files: List[str] = []
        self.warnings: List[str] = []
        self._state_lock: threading.Lock = threading.Lock()
        self._tls: threading.local = threading.local()

    def set_thread_progress_hook(self, hook: Optional[Callable[[str], None]]) -> None:
        """Définit le rappel de progression interne pour le thread courant."""
        self._tls.detail_hook = hook

    @property
    def cfg(self) -> PipelineConfig:
        """Alias de compatibilité vers la configuration active."""
        return self.config

    @property
    def enable_ocr(self) -> bool:
        """Indique si la reconnaissance optique de caractères est activée."""
        return bool(self.config.enable_ocr)

    @enable_ocr.setter
    def enable_ocr(self, value: bool) -> None:
        """Synchronise l'activation OCR sur PipelineConfig et DocumentExtractor."""
        flag: bool = bool(value)
        self.config.enable_ocr = flag
        if getattr(self.doc_extractor, "config", None) is not None:
            self.doc_extractor.config.enable_ocr = flag

    @property
    def enable_audio(self) -> bool:
        """Indique si la transcription audio/vidéo est activée."""
        return bool(self.config.enable_audio)

    @enable_audio.setter
    def enable_audio(self, value: bool) -> None:
        """Synchronise l'activation audio sur PipelineConfig."""
        self.config.enable_audio = bool(value)

    def get_worker_count(self) -> int:
        """Retourne le nombre de threads d'extraction configuré (max 4)."""
        if self.config.extraction_workers > 0:
            return min(4, int(self.config.extraction_workers))
        return min(4, max(1, os.cpu_count() or 2))

    def load_all_filter_contacts(self) -> Tuple[Dict[str, str], Set[str]]:
        """Charge les numéros et e-mails retenus pour le filtrage."""
        return self.filter_loader.load_all_filter_contacts()

    @staticmethod
    def load_tracking_set(tracking_file: str) -> Set[str]:
        """Charge les chemins déjà extraits depuis le fichier d'état."""
        if not tracking_file or not os.path.isfile(tracking_file):
            return set()
        with open(tracking_file, "r", encoding="utf-8", errors="ignore") as f_in:
            return {os.path.normpath(ln.strip()) for ln in f_in if ln.strip()}

    @staticmethod
    def save_tracking_set(tracking_file: str, entries: Set[str]) -> None:
        """Sauvegarde atomiquement les chemins extraits."""
        if tracking_file:
            DocumentTextUtils.atomic_write_text(
                tracking_file, "".join(f"{p}\n" for p in sorted(entries))
            )

    def collect_source_files(
        self, already_extracted: Optional[Set[str]] = None
    ) -> List[str]:
        """Recense les sources valides (hors ZIP, doublons et déjà traités)."""
        valid, zips, dups, warns = self.doc_writer.collect_valid_sources(
            already_extracted=already_extracted
        )
        self.skipped_zip_files = zips
        self.duplicate_source_files = dups
        self.warnings.extend(warns)
        return valid

    def collect_files(self, already_extracted: Optional[Set[str]] = None) -> List[str]:
        """Alias vers collect_source_files."""
        return self.collect_source_files(already_extracted=already_extracted)

    def _build_suggested_filename(self, doc: ExtractedDocument) -> str:
        """Délègue la construction du nom .txt à ExtractedDocumentWriter."""
        return self.doc_writer.build_suggested_filename(doc)

    def _write_extracted_doc(self, doc: ExtractedDocument) -> str:
        """Délègue l'écriture de la pièce extraite à ExtractedDocumentWriter."""
        return self.doc_writer.write_extracted_doc(doc)

    @staticmethod
    def _format_detail_unit(ext: str, cur_val: int, tot_val: int) -> str:
        """Formate l'unité de progression selon le format de fichier."""
        if ext == ".pdf":
            return f"page {cur_val}/{tot_val}" if tot_val > 0 else f"page {cur_val}"
        if ext in DocumentExtractionRunner.MEDIA_EXTS:
            c_m, c_s = divmod(max(0, cur_val), 60)
            if tot_val > 0:
                t_m, t_s = divmod(tot_val, 60)
                return f"{c_m:02d}:{c_s:02d} / {t_m:02d}:{t_s:02d}"
            return f"{c_m:02d}:{c_s:02d}"
        suffix: str = f"/{tot_val}" if tot_val > 0 else ""
        return f"{cur_val}{suffix} message(s)"

    def _build_file_progress_cb(self, norm_src: str) -> ProgressCallback:
        """Construit un callback régulé émettant l'avancement interne."""
        base_name: str = os.path.basename(norm_src)
        ext: str = os.path.splitext(norm_src)[-1].lower()
        last_ts: List[float] = [0.0]

        def _on_msg_progress(cur_val: int, tot_val: int) -> None:
            """Émet l'avancement interne vers le thread et la sortie standard."""
            now: float = time.monotonic()
            if cur_val > 1 and (now - last_ts[0]) < 0.35:
                return
            last_ts[0] = now
            unit_txt: str = self._format_detail_unit(ext, cur_val, tot_val)
            detail: str = f"{base_name} — {unit_txt}"
            hook = getattr(self._tls, "detail_hook", None)
            if callable(hook):
                hook(detail)
            print(f"[Lecture détail] {detail}...", flush=True)

        return _on_msg_progress

    def _process_media_file(self, norm_src: str, ext: str) -> List[str]:
        """Transcrit un média audio/vidéo et écrit le résultat extrait."""
        prog_cb = self._build_file_progress_cb(norm_src)
        body, err = self.comm_extractor.extract_audio(norm_src, on_progress=prog_cb)
        if body:
            period: str = DocumentTextUtils.resolve_file_period(
                body, os.path.basename(norm_src), norm_src
            )
            cat: str = (
                "Videos"
                if ext in {".mp4", ".avi", ".mov", ".mkv", ".webm"}
                else "Audio"
            )
            stem, _ = os.path.splitext(os.path.basename(norm_src))
            out_p: str = self._write_extracted_doc(
                ExtractedDocument(period, cat, f"{stem}.txt", body, norm_src)
            )
            return [out_p] if out_p else []
        if err:
            with self._state_lock:
                self.warnings.append(f"{os.path.basename(norm_src)} : {err}")
        return []

    def _extract_non_media_file(
        self,
        norm_src: str,
        ext: str,
        target_phones: Dict[str, str],
        allowed_emails: Set[str],
        sms_processed: Set[str],
        discovered_phones: Set[str],
        discovered_emails: Set[str],
    ) -> List[str]:
        """Extrait un document, courriel ou export SMS/chat non média."""
        has_wl: bool = self.filter_loader.has_active_whitelist()
        if has_wl and (
            (ext == ".xml" and not target_phones)
            or (ext in {".eml", ".mbox", ".msg", ".pst", ".ost"} and not allowed_emails)
        ):
            with self._state_lock:
                if ext == ".xml":
                    sms_processed.add(norm_src)
            return []
        res = self.doc_extractor.extract_file(
            norm_src,
            allowed_phones=target_phones if (has_wl or target_phones) else None,
            allowed_emails=allowed_emails if (has_wl or allowed_emails) else None,
            allowed_chat_names=self.filter_loader.load_allowed_chat_names(),
            allowed_chat_titles=self.filter_loader.load_allowed_chat_titles(),
            allowed_email_subjects=self.filter_loader.load_allowed_email_subjects(),
            on_progress=self._build_file_progress_cb(norm_src),
        )
        with self._state_lock:
            discovered_phones.update(res.discovered_phones)
            discovered_emails.update(res.discovered_emails)
            self.warnings.extend(res.warnings)
        written: List[str] = []
        for doc in res.documents:
            if out_p := self._write_extracted_doc(doc):
                written.append(out_p)
        return written

    def process_single_file(
        self,
        file_path: str,
        target_phones: Dict[str, str],
        allowed_emails: Set[str],
        already_extracted: Set[str],
        sms_processed: Set[str],
        discovered_phones: Set[str],
        discovered_emails: Set[str],
    ) -> List[str]:
        """Extrait un fichier source et retourne la liste des .txt écrits."""
        if self.stop_event.is_set():
            return []
        norm_src: str = os.path.normpath(file_path)
        ext: str = os.path.splitext(norm_src)[-1].lower()
        written: List[str] = (
            self._process_media_file(norm_src, ext)
            if ext in self.MEDIA_EXTS
            else self._extract_non_media_file(
                norm_src,
                ext,
                target_phones,
                allowed_emails,
                sms_processed,
                discovered_phones,
                discovered_emails,
            )
        )
        with self._state_lock:
            already_extracted.add(norm_src)
            if ext == ".xml":
                sms_processed.add(norm_src)
        return written

    def finalize_reports(
        self, discovered_phones: Set[str], discovered_emails: Set[str]
    ) -> None:
        """Consolide et écrit les rapports finaux d'extraction."""
        self.report_writer.finalize_reports(
            discovered_phones, discovered_emails, self.warnings
        )
