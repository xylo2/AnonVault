# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Orchestration parallèle de l'extraction multi-formats via DocumentExtractor."""
import os
import threading
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.comm_extractors import CommunicationExtractor
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import (
    DocumentExtractor,
    ExtractedDocument,
    create_document_extractor,
)
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.extraction_helpers import (
    ExtractionFilterLoader,
    ExtractionReportWriter,
)
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class DocumentExtractionRunner:
    """Exécute l'extraction multi-formats, SMS, chats et audio/vidéo."""

    MEDIA_EXTS: Set[str] = {
        ".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aup3",
        ".mp4", ".avi", ".mov", ".mkv", ".webm",
    }
    CATEGORY_ALIASES: Dict[str, str] = {
        "agenda": "Agendas",
        "agendas": "Agendas",
        "email": "Emails",
        "emails": "Emails",
        "chat": "Chats",
        "chats": "Chats",
        "image": "Images",
        "images": "Images",
        "video": "Videos",
        "videos": "Videos",
        "document": "Documents",
        "documents": "Documents",
    }

    def __init__(
        self,
        config: PipelineConfig,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        """Initialise l'extracteur avec la configuration du pipeline."""
        self.config: PipelineConfig = config
        self.stop_event: threading.Event = stop_event or threading.Event()
        self.filter_loader: ExtractionFilterLoader = ExtractionFilterLoader(config)
        self.report_writer: ExtractionReportWriter = ExtractionReportWriter(config)
        self.doc_extractor: DocumentExtractor = create_document_extractor(
            enable_ocr=config.enable_ocr,
            main_character_token=config.main_character_name,
            stop_event=self.stop_event,
        )
        self.comm_extractor: CommunicationExtractor = CommunicationExtractor(
            config=config,
            doc_extractor=self.doc_extractor,
            stop_event=self.stop_event,
        )
        self.skipped_zip_files: List[str] = []
        self.duplicate_source_files: List[str] = []
        self.warnings: List[str] = []
        self._state_lock: threading.Lock = threading.Lock()
    def get_worker_count(self) -> int:
        """Retourne le nombre de threads d'extraction configuré."""
        if self.config.extraction_workers > 0:
            return self.config.extraction_workers
        return min(6, max(1, os.cpu_count() or 2))

    def load_all_filter_contacts(self) -> Tuple[Dict[str, str], Set[str]]:
        """Charge les numéros et e-mails retenus pour le filtrage."""
        return self.filter_loader.load_all_filter_contacts()

    @staticmethod
    def load_tracking_set(tracking_file: str) -> Set[str]:
        """Charge les chemins déjà extraits depuis le fichier d'état."""
        items: Set[str] = set()
        if not tracking_file or not os.path.isfile(tracking_file):
            return items
        with open(tracking_file, "r", encoding="utf-8", errors="ignore") as f_in:
            for raw_ln in f_in:
                val: str = raw_ln.strip()
                if val:
                    items.add(os.path.normpath(val))
        return items

    @staticmethod
    def save_tracking_set(tracking_file: str, entries: Set[str]) -> None:
        """Sauvegarde atomiquement les chemins extraits."""
        if not tracking_file:
            return
        DocumentTextUtils.atomic_write_text(
            tracking_file, "".join(f"{p}\n" for p in sorted(entries))
        )

    def _is_already_anonymized_file(self, file_path: str) -> bool:
        """Ignore les fichiers portant le préfixe d'anonymisation."""
        base: str = os.path.basename(file_path).lower()
        prefix: str = (self.config.file_prefix or "anonymized_").lower()
        return base.startswith(prefix)
    def collect_source_files(
        self, already_extracted: Optional[Set[str]] = None
    ) -> List[str]:
        """Recense les sources valides (hors ZIP, doublons et déjà traités)."""
        done: Set[str] = {os.path.normcase(p) for p in (already_extracted or set())}
        ws_root: str = os.path.dirname(os.path.abspath(self.config.config_path))
        ignored_dups: Set[str] = DuplicateFilesManager(
            {"workspace_root": ws_root, "sources_dir": self.config.sources_dir}
        ).load_ignored_paths()
        candidates: List[str] = []
        seen_paths: Set[str] = set()
        if os.path.isdir(self.config.sources_dir):
            for root_p, dirs, files in os.walk(self.config.sources_dir):
                dirs[:] = [
                    d for d in sorted(dirs)
                    if d not in self.config.ignored_dirs and not d.startswith(".")
                ]
                for fn in sorted(files):
                    if not fn.startswith("."):
                        fp: str = os.path.normpath(os.path.join(root_p, fn))
                        nk: str = os.path.normcase(fp)
                        if nk not in seen_paths:
                            seen_paths.add(nk)
                            candidates.append(fp)
        linked, _ = LinkedSourcesManager(ws_root).expand_linked_files(
            self.config.ignored_dirs
        )
        for fp in linked:
            nk = os.path.normcase(fp)
            if nk not in seen_paths:
                seen_paths.add(nk)
                candidates.append(fp)
        self.skipped_zip_files.clear()
        self.duplicate_source_files.clear()
        seen_hashes: Set[str] = set()
        valid: List[str] = []
        for fp in candidates:
            nk = os.path.normcase(fp)
            if nk in done or nk in ignored_dups or self._is_already_anonymized_file(fp):
                continue
            if fp.lower().endswith(".zip"):
                self.skipped_zip_files.append(fp)
                self.warnings.append(
                    f"[ZIP] Archive '{os.path.basename(fp)}' non analysée par sécurité."
                )
                continue
            try:
                digest: str = DuplicateFilesManager.compute_sha256(fp)
            except OSError:
                continue
            if digest in seen_hashes:
                self.duplicate_source_files.append(fp)
                continue
            seen_hashes.add(digest)
            valid.append(fp)
        return valid
    def _build_suggested_filename(self, doc: ExtractedDocument) -> str:
        """Construit le nom .txt final en incluant le dossier parent si générique."""
        raw_name: str = doc.suggested_filename or "piece.txt"
        base_low: str = os.path.basename(raw_name).lower()
        src_p: str = getattr(doc, "source_path", "") or ""
        parent_dir: str = os.path.basename(os.path.dirname(src_p)) if src_p else ""
        if (
            parent_dir
            and base_low in {"messages.txt", "message_1.txt", "chat_messages.txt"}
            and parent_dir.lower() not in base_low
        ):
            stem, _ = os.path.splitext(os.path.basename(src_p))
            raw_name = f"chat_{parent_dir}_{stem}.txt"
        clean: str = DocumentTextUtils.sanitize_filename_component(raw_name)
        return clean if clean.lower().endswith(".txt") else f"{clean}.txt"

    def _write_extracted_doc(self, doc: ExtractedDocument) -> str:
        """Écrit une pièce extraite dans transcriptions/AAAA-MM/Catégorie/."""
        period: str = doc.period or "Date_Inconnue"
        if not self.config.date_filter.matches_period(period):
            return ""
        src_ext: str = os.path.splitext(getattr(doc, "source_path", "") or "")[-1].lower()
        raw_cat: str = "Agendas" if src_ext == ".ics" else (doc.category or "Documents").strip()
        cat: str = self.CATEGORY_ALIASES.get(raw_cat.lower(), raw_cat)
        out_dir: str = os.path.join(self.config.transcriptions_dir, period, cat)
        os.makedirs(out_dir, exist_ok=True)
        fname: str = self._build_suggested_filename(doc)
        out_path: str = os.path.normpath(os.path.join(out_dir, fname))
        DocumentTextUtils.atomic_write_text(out_path, doc.content.strip() + "\n")
        return out_path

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
        written: List[str] = []
        if ext in self.MEDIA_EXTS:
            body, err = self.comm_extractor.extract_audio(norm_src)
            if body:
                period: str = DocumentTextUtils.resolve_file_period(
                    body, os.path.basename(norm_src), norm_src
                )
                cat: str = "Videos" if ext in {".mp4", ".avi", ".mov", ".mkv", ".webm"} else "Audio"
                stem, _ = os.path.splitext(os.path.basename(norm_src))
                out_p = self._write_extracted_doc(
                    ExtractedDocument(period, cat, f"{stem}.txt", body, norm_src)
                )
                if out_p:
                    written.append(out_p)
            elif err:
                with self._state_lock:
                    self.warnings.append(f"{os.path.basename(norm_src)} : {err}")
        else:
            has_wl: bool = self.filter_loader.has_active_whitelist()
            if has_wl and (
                (ext == ".xml" and not target_phones)
                or (ext in {".eml", ".mbox", ".msg", ".pst", ".ost"} and not allowed_emails)
            ):
                with self._state_lock:
                    already_extracted.add(norm_src)
                    if ext == ".xml":
                        sms_processed.add(norm_src)
                return []
            eff_phones = target_phones if (has_wl or target_phones) else None
            eff_emails = allowed_emails if (has_wl or allowed_emails) else None
            res = self.doc_extractor.extract_file(
                norm_src,
                allowed_phones=eff_phones,
                allowed_emails=eff_emails,
                allowed_chat_names=self.filter_loader.load_allowed_chat_names(),
                allowed_chat_titles=self.filter_loader.load_allowed_chat_titles(),
            )
            with self._state_lock:
                discovered_phones.update(res.discovered_phones)
                discovered_emails.update(res.discovered_emails)
                self.warnings.extend(res.warnings)
            for doc in res.documents:
                out_p = self._write_extracted_doc(doc)
                if out_p:
                    written.append(out_p)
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
