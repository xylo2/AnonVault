# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Collecte des sources valides et écriture structurée des pièces extraites."""

import os
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.doc_extractor_bridge import ExtractedDocument
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class ExtractedDocumentWriter:
    """Formate les noms, filtre les doublons et écrit les pièces extraites."""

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

    def __init__(self, config: PipelineConfig) -> None:
        """Initialise l'écrivain avec la configuration active."""
        self.config: PipelineConfig = config

    def is_already_anonymized_file(self, file_path: str) -> bool:
        """Ignore les fichiers portant le préfixe d'anonymisation."""
        base: str = os.path.basename(file_path).lower()
        prefix: str = (self.config.file_prefix or "anonymized_").lower()
        return base.startswith(prefix)

    def collect_valid_sources(
        self,
        already_extracted: Optional[Set[str]] = None,
    ) -> Tuple[List[str], List[str], List[str], List[str]]:
        """Retourne (valides, zip_ignores, doublons, avertissements)."""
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
                    d
                    for d in sorted(dirs)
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
        return self._filter_candidates(candidates, done, ignored_dups)

    def _filter_candidates(
        self,
        candidates: List[str],
        done: Set[str],
        ignored_dups: Set[str],
    ) -> Tuple[List[str], List[str], List[str], List[str]]:
        """
        Filtre les archives ZIP, les doublons SHA-256 et les fichiers déjà extraits.
        """
        skipped_zips: List[str] = []
        duplicates: List[str] = []
        warnings: List[str] = []
        seen_hashes: Set[str] = set()
        valid: List[str] = []
        for fp in candidates:
            nk: str = os.path.normcase(fp)
            if nk in done or nk in ignored_dups or self.is_already_anonymized_file(fp):
                continue
            if fp.lower().endswith(".zip"):
                skipped_zips.append(fp)
                warnings.append(
                    f"[ZIP] Archive '{os.path.basename(fp)}' non analysée par sécurité."
                )
                continue
            try:
                digest: str = DuplicateFilesManager.compute_sha256(fp)
            except OSError:
                continue
            if digest in seen_hashes:
                duplicates.append(fp)
                continue
            seen_hashes.add(digest)
            valid.append(fp)
        return valid, skipped_zips, duplicates, warnings

    def build_suggested_filename(self, doc: ExtractedDocument) -> str:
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

    def write_extracted_doc(self, doc: ExtractedDocument) -> str:
        """Écrit une pièce extraite dans transcriptions/AAAA-MM/Catégorie/."""
        period: str = doc.period or "Date_Inconnue"
        if not self.config.date_filter.matches_period(period):
            return ""
        src_ext: str = os.path.splitext(getattr(doc, "source_path", "") or "")[
            -1
        ].lower()
        raw_cat: str = (
            "Agendas" if src_ext == ".ics" else (doc.category or "Documents").strip()
        )
        cat: str = self.CATEGORY_ALIASES.get(raw_cat.lower(), raw_cat)
        out_dir: str = os.path.join(self.config.transcriptions_dir, period, cat)
        os.makedirs(out_dir, exist_ok=True)
        fname: str = self.build_suggested_filename(doc)
        out_path: str = os.path.normpath(os.path.join(out_dir, fname))
        DocumentTextUtils.atomic_write_text(out_path, doc.content.strip() + "\n")
        return out_path
