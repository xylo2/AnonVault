# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Orchestre l'extraction des sources brutes via DocumentExtractor et AudioTranscriber."""

import hashlib
import os
import threading
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.comm_cache_index import CommunicationExtractionCache
from doc_anonymizer.comm_extractors import CommunicationExtractor
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import (
    DocumentExtractor,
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
    """
    Orchestre l'extraction des sources brutes vers transcriptions/
    tout en collectant les numéros, e-mails et doublons ignorés.
    """

    def __init__(
        self,
        config: PipelineConfig,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        """Initialise les extracteurs délégués (DocumentExtractor + audio)."""
        self.config: PipelineConfig = config
        self.stop_event: threading.Event = stop_event or threading.Event()
        token_val: str = str(
            getattr(config, "main_character_placeholder", "Utilisateur_A")
        )
        self.doc_extractor: DocumentExtractor = create_document_extractor(
            enable_ocr=config.enable_ocr,
            main_character_token=token_val,
            stop_event=self.stop_event,
        )
        self.comm_extractor: CommunicationExtractor = CommunicationExtractor(
            config=config,
            stop_event=self.stop_event,
        )
        self.filter_loader: ExtractionFilterLoader = ExtractionFilterLoader(config)
        self.report_writer: ExtractionReportWriter = ExtractionReportWriter(config)
        audits_dir: str = os.path.dirname(
            os.path.abspath(config.extraction_report_file)
        )
        self.comm_cache: CommunicationExtractionCache = (
            CommunicationExtractionCache(audits_dir)
        )
        self._seen_content_hashes: Set[str] = set()
        self._write_lock: threading.Lock = threading.Lock()
        self.skipped_zip_files: List[str] = []
        self.duplicate_source_files: List[str] = []
        self._zip_lock: threading.Lock = threading.Lock()
        self._warnings: List[str] = []
    def get_worker_count(self) -> int:
        """Retourne le nombre de workers parallèles borné entre 1 et 8."""
        if self.config.extraction_workers > 0:
            return min(8, self.config.extraction_workers)
        cpu_count: int = os.cpu_count() or 2
        return max(1, min(4, cpu_count))

    @staticmethod
    def load_tracking_set(tracking_file: str) -> Set[str]:
        """Charge l'ensemble des chemins déjà traités depuis un fichier suivi."""
        items: Set[str] = set()
        if not tracking_file or not os.path.exists(tracking_file):
            return items
        with open(tracking_file, "r", encoding="utf-8", errors="ignore") as f_in:
            for line in f_in:
                stripped: str = line.strip()
                if stripped and not stripped.startswith("#"):
                    items.add(os.path.normpath(stripped))
        return items

    @staticmethod
    def save_tracking_set(tracking_file: str, items: Set[str]) -> None:
        """Sauvegarde de façon atomique la liste des chemins déjà traités."""
        if not tracking_file:
            return
        parent: str = os.path.dirname(os.path.abspath(tracking_file))
        if parent:
            os.makedirs(parent, exist_ok=True)
        content: str = "\n".join(sorted(items)) + ("\n" if items else "")
        DocumentTextUtils.atomic_write_text(tracking_file, content)

    def _log_extraction_warning(self, msg: str) -> None:
        """Enregistre un avertissement unique dans le journal d'extraction."""
        with self._zip_lock:
            if msg not in self._warnings:
                self._warnings.append(msg)

    def _get_ignored_duplicate_paths(self, ws_root: str) -> Set[str]:
        """Charge les doublons ignorés (JSON ou auto-détection binaire)."""
        mgr = DuplicateFilesManager(
            {"workspace_root": ws_root, "sources_dir": self.config.sources_dir}
        )
        if os.path.isfile(mgr.selection_file):
            return mgr.load_ignored_paths()
        auto_ignored: Set[str] = set()
        self.duplicate_source_files.clear()
        for item in mgr.find_duplicate_items():
            if not item.get("selected"):
                raw_p: str = os.path.normpath(str(item["path"]))
                auto_ignored.add(os.path.normcase(raw_p))
                self.duplicate_source_files.append(raw_p)
        return auto_ignored
    def collect_source_files(
        self, already_extracted: Optional[Set[str]] = None
    ) -> List[str]:
        """Parcourt les sources et dossiers liés en excluant les doublons."""
        excluded: Set[str] = already_extracted or set()
        ws_root: str = os.path.dirname(os.path.abspath(self.config.config_path))
        ignored_dups: Set[str] = self._get_ignored_duplicate_paths(ws_root)
        candidates: List[str] = []
        seen: Set[str] = set()
        if os.path.isdir(self.config.sources_dir):
            for root_p, dirs, files in os.walk(self.config.sources_dir):
                dirs[:] = [
                    d for d in sorted(dirs)
                    if d not in self.config.ignored_dirs and not d.startswith(".")
                ]
                for fname in sorted(files):
                    low_fn: str = fname.lower()
                    if fname.startswith(".") or low_fn.startswith(("anonymise_", "anonymized_")):
                        continue
                    full_p: str = os.path.normpath(os.path.join(root_p, fname))
                    if os.path.normcase(full_p) in ignored_dups:
                        continue
                    if full_p not in excluded and full_p not in seen:
                        seen.add(full_p)
                        candidates.append(full_p)
        linked_mgr = LinkedSourcesManager(ws_root)
        linked_files, missing_links = linked_mgr.expand_linked_files(self.config.ignored_dirs)
        for missing_p in missing_links:
            warn_m: str = f"[EMPLACEMENT EXTERNE INDISPONIBLE] '{missing_p}' -> support débranché ou inaccessible."
            print(warn_m, flush=True)
            self._log_extraction_warning(warn_m)
        for full_p in linked_files:
            if os.path.normcase(full_p) not in ignored_dups and full_p not in excluded and full_p not in seen:
                seen.add(full_p)
                candidates.append(full_p)
        return candidates

    def load_all_filter_contacts(self) -> Tuple[Dict[str, str], Set[str]]:
        """Charge les numéros et adresses e-mail autorisés."""
        return self.filter_loader.load_all_filter_contacts()

    def _write_period_output(
        self, period: str, category: str, out_name: str, text: str
    ) -> Optional[str]:
        """Nettoie, filtre par période, dédoublonne et écrit la pièce extraite."""
        resolved_period: str = period or "Date_Inconnue"
        if not self.config.date_filter.matches_period(resolved_period):
            return None
        cleaned: str = DocumentTextUtils.clean_extracted_text(text)
        if not cleaned:
            return None
        digest: str = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        with self._write_lock:
            if digest in self._seen_content_hashes:
                return None
            self._seen_content_hashes.add(digest)
        out_dir: str = os.path.join(
            self.config.transcriptions_dir, resolved_period, category
        )
        os.makedirs(out_dir, exist_ok=True)
        safe_fn: str = DocumentTextUtils.sanitize_filename_component(out_name)
        out_path: str = os.path.join(out_dir, safe_fn)
        DocumentTextUtils.atomic_write_text(out_path, cleaned + "\n")
        return out_path
    def _extract_sms_cached(
        self, file_path: str, stem: str, target_phones: Dict[str, str],
        sms_processed: Set[str], disc_phones: Set[str], disc_emails: Set[str],
    ) -> List[str]:
        """Indexe un export SMS XML via DocumentExtractor.sms avec cache disque."""
        def _build_sms_index() -> Dict[str, Any]:
            """Construit l'index complet sans filtrage pour mise en cache."""
            class _CatchAllPhones(dict):  # type: ignore[type-arg]
                """Dictionnaire attrape-tout marquant chaque numéro par jeton."""
                def __contains__(self, k: object) -> bool:
                    """Retourne toujours True."""
                    return True

                def __getitem__(self, k: str) -> str:
                    """Retourne un marqueur temporaire par numéro."""
                    return f"__NUM_{k}__"

            local_p: Set[str] = set()
            by_m, errs = self.doc_extractor.sms.extract_sms_xml(
                file_path, _CatchAllPhones(), local_p
            )
            sep: str = "-" * 40 + "\n"
            indexed_months: Dict[str, List[List[Any]]] = {}
            for per, month_txt in by_m.items():
                parts = [p for p in month_txt.split(sep) if p.strip()]
                indexed_months[per] = [[0, f"{p.rstrip()}\n{sep}"] for p in parts]
            return {
                "by_month": indexed_months,
                "errors": errs,
                "phones": sorted(local_p),
                "emails": [],
            }

        cached = self.comm_cache.get_or_build(file_path, "sms_xml", _build_sms_index)
        for e in cached.get("errors", []):
            self._log_extraction_warning(str(e))
        disc_phones.update(cached.get("phones", []))
        disc_emails.update(cached.get("emails", []))

        strict_wl: bool = self.filter_loader.has_active_whitelist()
        if not target_phones and strict_wl:
            return []

        fname: str = os.path.basename(file_path)
        generated: List[str] = []
        for period, entries in sorted(cached.get("by_month", {}).items()):
            kept_blocks: List[str] = []
            for _, raw_blk in entries:
                blk: str = str(raw_blk)
                if not target_phones:
                    kept_blocks.append(blk.replace("__NUM_", "").replace("__", ""))
                    continue
                matched: bool = False
                for ph, alias in target_phones.items():
                    marker: str = f"__NUM_{ph}__"
                    if marker in blk:
                        sms_processed.add(f"{fname}|{ph}")
                        blk = blk.replace(marker, alias)
                        matched = True
                if matched:
                    kept_blocks.append(blk.replace("__NUM_", "").replace("__", ""))
            if kept_blocks:
                out_p = self._write_period_output(
                    period, "SMS", f"sms_{stem}.txt", "".join(kept_blocks)
                )
                if out_p:
                    generated.append(out_p)
        return generated

    def process_single_file(
        self, file_path: str, target_phones: Dict[str, str],
        allowed_emails: Set[str], already_extracted: Set[str],
        sms_processed: Set[str], disc_phones: Set[str], disc_emails: Set[str],
    ) -> List[str]:
        """Extrait un fichier source via DocumentExtractor ou le pipeline audio."""
        norm_p: str = os.path.normpath(file_path)
        if self.stop_event.is_set() or not os.path.isfile(norm_p):
            return []
        fname: str = os.path.basename(norm_p)
        stem, ext_raw = os.path.splitext(fname)
        ext: str = ext_raw.lower()
        generated: List[str] = []

        if ext == ".zip":
            with self._zip_lock:
                if norm_p not in self.skipped_zip_files:
                    self.skipped_zip_files.append(norm_p)
            self._log_extraction_warning(
                f"[ARCHIVE ZIP IGNORÉE] '{fname}' -> archive non analysée par sécurité, décompressez-la."
            )
            with self._write_lock:
                already_extracted.add(norm_p)
            return []
        if self.config.ignore_google_chat_images and ext in {".png", ".jpg", ".jpeg", ".gif", ".webp"}:
            if "google chat" in norm_p.lower():
                with self._write_lock:
                    already_extracted.add(norm_p)
                return []

        if ext == ".xml":
            generated = self._extract_sms_cached(
                norm_p, stem, target_phones, sms_processed, disc_phones, disc_emails
            )
            with self._write_lock:
                already_extracted.add(norm_p)
            return generated

        if ext in {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".mp4", ".avi", ".mov", ".mkv", ".webm", ".aup3"}:
            cat_av: str = "Videos" if ext in {".mp4", ".avi", ".mov", ".mkv", ".webm"} else "Audio"
            raw_av, err_av = (
                self.comm_extractor.extract_video(norm_p) if cat_av == "Videos"
                else (self.comm_extractor.extract_audacity_aup3(norm_p) if ext == ".aup3" else self.comm_extractor.extract_audio(norm_p))
            )
            if err_av:
                self._log_extraction_warning(f"{fname} -> {err_av}")
            if raw_av:
                period_av = DocumentTextUtils.resolve_file_period(raw_av, fname, norm_p)
                out_p = self._write_period_output(period_av, cat_av, f"{stem}.txt", raw_av)
                if out_p:
                    generated.append(out_p)
            with self._write_lock:
                already_extracted.add(norm_p)
            return generated

        if self.doc_extractor.is_supported_file(norm_p) or ext in {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}:
            strict_wl: bool = self.filter_loader.has_active_whitelist()
            if ext in {".mbox", ".eml", ".msg", ".pst", ".ost"} and strict_wl and not allowed_emails:
                with self._write_lock:
                    already_extracted.add(norm_p)
                return []
            eff_emails: Optional[Set[str]] = allowed_emails if (allowed_emails or strict_wl) else None
            res_ext = self.doc_extractor.extract_file(
                norm_p,
                allowed_phones=target_phones or None,
                allowed_emails=eff_emails,
                allowed_chat_names=self.filter_loader.load_allowed_chat_names(),
                allowed_chat_titles=self.filter_loader.load_allowed_chat_titles(),
            )
            for w_msg in res_ext.warnings:
                self._log_extraction_warning(f"{fname} -> {w_msg}")
            with self._write_lock:
                disc_phones.update(res_ext.discovered_phones)
                disc_emails.update(res_ext.discovered_emails)
            parent_tag: str = DocumentTextUtils.sanitize_filename_component(
                os.path.basename(os.path.dirname(norm_p))
            )
            for doc_item in res_ext.documents:
                cat_out: str = "Agendas" if ext == ".ics" else doc_item.category
                out_fn: str = f"chat_{parent_tag}_{stem}.txt" if ext == ".json" else doc_item.suggested_filename
                out_p = self._write_period_output(doc_item.period, cat_out, out_fn, doc_item.content)
                if out_p:
                    generated.append(out_p)
        else:
            self._log_extraction_warning(f"[FORMAT IGNORÉ] '{fname}' (extension non prise en charge).")

        with self._write_lock:
            already_extracted.add(norm_p)
        return generated

    def finalize_reports(
        self, discovered_phones: Set[str], discovered_emails: Set[str]
    ) -> None:
        """Écrit les rapports finaux d'extraction et d'identifiants découverts."""
        self.report_writer.finalize_reports(
            discovered_phones, discovered_emails, self._warnings
        )
