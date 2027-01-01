# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Exportation chronologique et nominative du Pack Avocat et du Dossier Complet."""

import os
import shutil
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.ai_batch_compactor import (
    collect_parent_bodies,
    strip_known_email_history,
)
from doc_anonymizer.date_range_filter import DateRangeFilter
from doc_anonymizer.dossier_docx_writer import (
    build_dossier_zip,
    populate_pieces_directory,
    write_nominative_report_docx,
    write_recueil_docx,
)
from doc_anonymizer.dossier_piece_collector import (
    AUDIO_EXTS,
    HEADER_RE,
    IMAGE_EXTS,
    MONTH_RE,
    collect_from_results_fallback,
    collect_from_transcriptions,
    detect_media_kind,
    format_piece_record,
    load_source_lookup,
    resolve_piece_date,
)
from doc_anonymizer.text_utils import DocumentTextUtils


class LawyerDossierExporter:
    """
    Génère un Pack Avocat structuré, nominatif et chronologique à partir des
    transcriptions extraites (extracted_texts/) et des sources originales.
    """

    HEADER_RE = HEADER_RE
    MONTH_RE = MONTH_RE
    AUDIO_EXTS: Set[str] = AUDIO_EXTS
    IMAGE_EXTS: Set[str] = IMAGE_EXTS

    def __init__(
        self,
        results_dir: str,
        export_dir: str,
        transcriptions_dir: Optional[str] = None,
        sources_dir: Optional[str] = None,
        mapping_file: Optional[str] = None,
        selected_extracted_files: Optional[Set[str]] = None,
        date_filter: Optional[DateRangeFilter] = None,
        clean_metadata: bool = True,
        deduplicate_email_history: bool = True,
    ) -> None:
        """Initialise les chemins et filtres d'exportation du dossier."""
        self.results_dir: str = results_dir
        self.export_dir: str = export_dir
        ws_root: str = os.path.dirname(os.path.abspath(results_dir))
        self.transcriptions_dir: str = transcriptions_dir or os.path.join(
            ws_root, "extracted_texts"
        )
        self.sources_dir: str = sources_dir or os.path.join(ws_root, "input_documents")
        self.mapping_file: str = mapping_file or os.path.join(
            ws_root, "audits", "source_files_mapping.json"
        )
        self.selected_extracted_files: Optional[Set[str]] = (
            {os.path.normpath(p).lower() for p in selected_extracted_files}
            if selected_extracted_files is not None
            else None
        )
        self.date_filter: Optional[DateRangeFilter] = date_filter
        self.clean_metadata: bool = clean_metadata
        self.deduplicate_email_history: bool = deduplicate_email_history

    def _load_source_lookup(self) -> Tuple[Dict[str, str], Dict[str, str]]:
        """Délègue la construction des tables de correspondance des sources."""
        return load_source_lookup(self.mapping_file, self.sources_dir)

    @staticmethod
    def _detect_media_kind(orig_path: str, sub_category: str) -> str:
        """Délègue la détection du type de média."""
        return detect_media_kind(orig_path, sub_category)

    @classmethod
    def _resolve_piece_date(cls, parent_period: str, filename: str, body: str) -> str:
        """Délègue la résolution de période AAAA-MM."""
        return resolve_piece_date(parent_period, filename, body)

    def _matches_date_filter(self, date_tag: str) -> bool:
        """Indique si la période AAAA-MM de la pièce entre dans date_filter."""
        if self.date_filter is None or not self.date_filter.is_active:
            return True
        return self.date_filter.matches_period(date_tag)

    def collect_nominative_pieces(self) -> List[Dict[str, str]]:
        """Rassemble, trie chronologiquement et numérote toutes les pièces."""
        ext_to_orig, stem_to_orig = self._load_source_lookup()
        raw_entries = collect_from_transcriptions(
            self.transcriptions_dir,
            self.selected_extracted_files,
            ext_to_orig,
            stem_to_orig,
            self._matches_date_filter,
        )
        if not raw_entries:
            raw_entries = collect_from_results_fallback(
                self.results_dir,
                self.selected_extracted_files,
                self._matches_date_filter,
            )
        raw_entries.sort(key=lambda item: (next(iter(item)), item[1].lower()))
        parent_bodies: Set[str] = (
            collect_parent_bodies([body for _, _, body, _, _ in raw_entries])
            if self.deduplicate_email_history
            else set()
        )
        pieces: List[Dict[str, str]] = []
        for num, (date_tag, title_lbl, body, orig_path, media_kind) in enumerate(
            raw_entries, start=1
        ):
            final_body: str = (
                strip_known_email_history(body, parent_bodies)
                if self.deduplicate_email_history
                else body
            )
            pieces.append(
                format_piece_record(
                    num, date_tag, title_lbl, final_body, orig_path, media_kind
                )
            )
        return pieces

    def collect_anonymized_pieces(self) -> List[Dict[str, str]]:
        """Alias conservé pour compatibilité avec les appelants existants."""
        return self.collect_nominative_pieces()

    def _write_recueil_docx(self, docx_path: str, pieces: List[Dict[str, str]]) -> None:
        """Délègue l'écriture du recueil Word chronologique."""
        write_recueil_docx(docx_path, pieces, clean_metadata=self.clean_metadata)

    def _populate_pieces_dir(
        self,
        pieces_sub: str,
        bordereau_csv: str,
        pieces: List[Dict[str, str]],
        copy_all_originals: bool = False,
    ) -> None:
        """Délègue la création du bordereau CSV et la copie des pièces."""
        populate_pieces_directory(
            pieces_sub,
            bordereau_csv,
            pieces,
            copy_all_originals=copy_all_originals,
            clean_metadata=self.clean_metadata,
        )

    def export_lawyer_pack(self) -> Tuple[int, str]:
        """Génère le Pack Avocat complet avec recueil Word, CSV et ZIP."""
        pieces: List[Dict[str, str]] = self.collect_nominative_pieces()
        if os.path.isdir(self.export_dir):
            shutil.rmtree(self.export_dir, ignore_errors=True)
        os.makedirs(self.export_dir, exist_ok=True)
        pieces_sub: str = os.path.join(self.export_dir, "Pieces_Numerotees")
        os.makedirs(pieces_sub, exist_ok=True)
        bordereau_csv: str = os.path.join(self.export_dir, "Bordereau_des_Pieces.csv")
        self._populate_pieces_dir(
            pieces_sub, bordereau_csv, pieces, copy_all_originals=False
        )
        docx_path: str = os.path.join(
            self.export_dir, "Recueil_Chronologique_Avocat.docx"
        )
        self._write_recueil_docx(docx_path, pieces)
        zip_path: str = os.path.join(self.export_dir, "Pack_Avocat_Complet.zip")
        build_dossier_zip(
            zip_path,
            [
                (bordereau_csv, "Bordereau_des_Pieces.csv"),
                (docx_path, "Recueil_Chronologique_Avocat.docx"),
            ],
            pieces_sub,
            "Pieces_Numerotees",
        )
        return len(pieces), self.export_dir

    def export_ai_complete_dossier(
        self, nominative_report_text: str, create_zip: bool = True
    ) -> Tuple[int, str, str]:
        """Constitue le dossier complet nominatif depuis le compte-rendu IA."""
        pieces: List[Dict[str, str]] = self.collect_nominative_pieces()
        if os.path.isdir(self.export_dir):
            shutil.rmtree(self.export_dir, ignore_errors=True)
        os.makedirs(self.export_dir, exist_ok=True)
        pieces_sub: str = os.path.join(self.export_dir, "Pieces_Originales")
        os.makedirs(pieces_sub, exist_ok=True)
        report_md: str = os.path.join(
            self.export_dir, "00_Compte_Rendu_IA_Nominatif.md"
        )
        DocumentTextUtils.atomic_write_text(
            report_md, nominative_report_text.strip() + "\n"
        )
        report_docx: str = os.path.join(
            self.export_dir, "00_Compte_Rendu_IA_Nominatif.docx"
        )
        write_nominative_report_docx(
            report_docx, nominative_report_text, clean_metadata=self.clean_metadata
        )
        bordereau_csv: str = os.path.join(
            self.export_dir, "01_Bordereau_des_Pieces.csv"
        )
        self._populate_pieces_dir(
            pieces_sub, bordereau_csv, pieces, copy_all_originals=True
        )
        recueil_docx: str = os.path.join(
            self.export_dir, "02_Recueil_Chronologique.docx"
        )
        self._write_recueil_docx(recueil_docx, pieces)
        zip_path: str = ""
        if create_zip:
            zip_path = os.path.join(self.export_dir, "Dossier_Complet_Nominatif.zip")
            build_dossier_zip(
                zip_path,
                [
                    (report_md, "00_Compte_Rendu_IA_Nominatif.md"),
                    (report_docx, "00_Compte_Rendu_IA_Nominatif.docx"),
                    (bordereau_csv, "01_Bordereau_des_Pieces.csv"),
                    (recueil_docx, "02_Recueil_Chronologique.docx"),
                ],
                pieces_sub,
                "Pieces_Originales",
            )
        return len(pieces), self.export_dir, zip_path
