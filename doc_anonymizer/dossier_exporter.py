# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module dossier_exporter.py."""

import csv
import json
import os
import re
import shutil
import zipfile
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.date_range_filter import DateRangeFilter
from doc_anonymizer.metadata_cleaner import MetadataCleaner
from doc_anonymizer.text_utils import DocumentTextUtils

try:
    import docx
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    docx = None  # type: ignore[assignment]


class LawyerDossierExporter:
    """
    Génère un Pack Avocat structuré, nominatif et chronologique à partir des
    transcriptions extraites (extracted_texts/) et des sources originales.
    """

    HEADER_RE = re.compile(
        r"={10,}\s*\n\s*(?:FICHIER|SOURCE|DOCUMENT)\s*:\s*(.+?)\s*\n\s*={10,}",
        re.IGNORECASE,
    )
    MONTH_RE = re.compile(r"(?:^|[^0-9])(20\d{2}[-/](?:0[1-9]|1[0-2]))(?:$|[^0-9])")
    AUDIO_EXTS: Set[str] = {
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
    IMAGE_EXTS: Set[str] = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}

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
    ) -> None:
        """Fonction __init__."""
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

    def _load_source_lookup(self) -> Tuple[Dict[str, str], Dict[str, str]]:
        """Fonction _load_source_lookup."""
        ext_to_orig: Dict[str, str] = {}
        stem_to_orig: Dict[str, str] = {}

        if os.path.isfile(self.mapping_file):
            try:
                with open(self.mapping_file, "r", encoding="utf-8") as f_in:
                    payload = json.load(f_in)
                files_map = (
                    payload.get("files", payload) if isinstance(payload, dict) else {}
                )
                if isinstance(files_map, dict):
                    for meta in files_map.values():
                        if not isinstance(meta, dict):
                            continue
                        ext_f: str = str(meta.get("extracted_file") or "").strip()
                        orig_f: str = str(
                            meta.get("original_source_file") or ""
                        ).strip()
                        if ext_f and orig_f and os.path.isfile(orig_f):
                            ext_to_orig[os.path.normpath(ext_f).lower()] = orig_f
            except Exception:
                pass
        if os.path.isdir(self.sources_dir):
            for root_p, _, files in os.walk(self.sources_dir):
                for fn in sorted(files):
                    if fn.startswith("."):
                        continue
                    full_p: str = os.path.normpath(os.path.join(root_p, fn))
                    stem_low, _ = os.path.splitext(fn.lower())
                    stem_to_orig.setdefault(stem_low, full_p)

        return ext_to_orig, stem_to_orig

    @staticmethod
    def _detect_media_kind(orig_path: str, sub_category: str) -> str:
        """Fonction _detect_media_kind."""
        ext: str = os.path.splitext(orig_path)[-1].lower() if orig_path else ""
        cat_low: str = (sub_category or "").lower()
        if ext in LawyerDossierExporter.AUDIO_EXTS or cat_low in {"audio", "videos"}:
            return "audio"
        if ext in LawyerDossierExporter.IMAGE_EXTS or cat_low == "images":
            return "image"
        return "document"

    @classmethod
    def _resolve_piece_date(cls, parent_period: str, filename: str, body: str) -> str:
        """
        Détermine la période AAAA-MM fiable en évitant les faux positifs de numéros de
        contrat.
        """
        m_folder = cls.MONTH_RE.search(parent_period or "")
        if m_folder:
            return m_folder.group(1).replace("/", "-")
        from_fn: Optional[str] = DocumentTextUtils.detect_period_in_text(filename)
        if from_fn:
            return from_fn
        from_body: Optional[str] = DocumentTextUtils.detect_period_in_text(body[:800])
        if from_body:
            return from_body
        m_fallback = cls.MONTH_RE.search(filename)
        return m_fallback.group(1).replace("/", "-") if m_fallback else "0000-00"

    def _matches_date_filter(self, date_tag: str) -> bool:
        """Indique si la période AAAA-MM de la pièce entre dans date_filter."""
        if self.date_filter is None or not self.date_filter.is_active:
            return True
        return self.date_filter.matches_period(date_tag)

    def collect_nominative_pieces(self) -> List[Dict[str, str]]:
        """Fonction collect_nominative_pieces."""
        ext_to_orig, stem_to_orig = self._load_source_lookup()
        raw_entries: List[Tuple[str, str, str, str, str]] = []

        if os.path.isdir(self.transcriptions_dir):
            for root_p, _, files in os.walk(self.transcriptions_dir):
                sub_cat: str = os.path.basename(root_p)
                parent_period: str = os.path.basename(os.path.dirname(root_p))
                for fn in sorted(files):
                    if (
                        fn.startswith(".")
                        or fn in {"rapport_extraction.txt", "extraction_report.txt"}
                        or not fn.lower().endswith(".txt")
                    ):
                        continue
                    full_txt: str = os.path.normpath(os.path.join(root_p, fn))
                    if (
                        self.selected_extracted_files is not None
                        and full_txt.lower() not in self.selected_extracted_files
                    ):
                        continue
                    try:
                        with open(
                            full_txt, "r", encoding="utf-8", errors="replace"
                        ) as f_in:
                            body: str = f_in.read().strip()
                    except OSError:
                        continue
                    if not body:
                        continue

                    date_tag: str = self._resolve_piece_date(parent_period, fn, body)
                    if not self._matches_date_filter(date_tag):
                        continue
                    stem_low, _ = os.path.splitext(fn.lower())
                    orig_path: str = ext_to_orig.get(
                        full_txt.lower()
                    ) or stem_to_orig.get(stem_low, "")
                    media_kind: str = self._detect_media_kind(orig_path, sub_cat)
                    display_title: str = (
                        os.path.basename(orig_path) if orig_path else fn
                    )
                    raw_entries.append(
                        (date_tag, display_title, body, orig_path, media_kind)
                    )
        if (
            not raw_entries
            and self.selected_extracted_files is None
            and os.path.isdir(self.results_dir)
        ):
            for root_p, _, files in os.walk(self.results_dir):
                for fn in sorted(files):
                    if not fn.lower().endswith(".txt"):
                        continue
                    fpath: str = os.path.join(root_p, fn)
                    try:
                        with open(
                            fpath, "r", encoding="utf-8", errors="replace"
                        ) as f_in:
                            content: str = f_in.read()
                    except OSError:
                        continue
                    matches = list(self.HEADER_RE.finditer(content))
                    if not matches:
                        d_tag: str = self._resolve_piece_date("", fn, content)
                        if self._matches_date_filter(d_tag):
                            raw_entries.append(
                                (d_tag, fn, content.strip(), "", "document")
                            )
                        continue
                    for idx, match in enumerate(matches):
                        src_label: str = match.group(1).strip()
                        start_pos: int = match.end()
                        end_pos: int = (
                            matches[idx + 1].start()
                            if idx + 1 < len(matches)
                            else len(content)
                        )
                        body_part: str = content[start_pos:end_pos].strip()
                        if not body_part:
                            continue
                        d_tag = self._resolve_piece_date("", src_label, body_part)
                        if self._matches_date_filter(d_tag):
                            raw_entries.append(
                                (d_tag, src_label, body_part, "", "document")
                            )
        raw_entries.sort(key=lambda item: (next(iter(item)), item[1].lower()))
        pieces: List[Dict[str, str]] = []
        for num, (date_tag, title_lbl, body, orig_path, media_kind) in enumerate(
            raw_entries, start=1
        ):
            base_stem, _ = os.path.splitext(os.path.basename(title_lbl))
            clean_stem: str = (
                re.sub(r"[^\w\-. ]+", "_", base_stem).strip("_")
                or f"Document_{num:03d}"
            )
            clean_stem = clean_stem[:42]

            if media_kind == "audio":
                txt_filename: str = (
                    f"Piece_{num:03d}_{date_tag}_{clean_stem}_TRANSCRIPTION.txt"
                )
            elif media_kind == "image":
                txt_filename = f"Piece_{num:03d}_{date_tag}_{clean_stem}_OCR.txt"
            else:
                txt_filename = f"Piece_{num:03d}_{date_tag}_{clean_stem}.txt"

            orig_copy_name: str = ""
            if (
                orig_path
                and os.path.isfile(orig_path)
                and media_kind in {"audio", "image"}
            ):
                orig_ext: str = os.path.splitext(orig_path)[-1].lower()
                orig_copy_name = (
                    f"Piece_{num:03d}_{date_tag}_{clean_stem}_ORIGINAL{orig_ext}"
                )

            pieces.append(
                {
                    "numero": f"Pièce n°{num:03d}",
                    "code_fichier": txt_filename,
                    "fichier_original_copie": orig_copy_name,
                    "chemin_original_source": orig_path,
                    "type_media": media_kind,
                    "date": date_tag if date_tag != "0000-00" else "Date non précisée",
                    "intitule": title_lbl,
                    "contenu": body,
                }
            )
        return pieces

    def collect_anonymized_pieces(self) -> List[Dict[str, str]]:
        """Fonction collect_anonymized_pieces."""
        return self.collect_nominative_pieces()

    def _write_recueil_docx(self, docx_path: str, pieces: List[Dict[str, str]]) -> None:
        """Écrit le recueil chronologique Word des pièces retenues."""
        if docx is None:
            return
        doc = docx.Document()
        if self.clean_metadata:
            doc.core_properties.author = ""
            doc.core_properties.last_modified_by = ""
        title = doc.add_heading("RECUEIL CHRONOLOGIQUE DES PIÈCES DU DOSSIER", level=0)
        if title.runs:
            next(iter(title.runs)).font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
        doc.add_paragraph(
            f"Total des pièces classées chronologiquement : {len(pieces)}.\n"
            "Note : Les enregistrements audio sont accompagnés de leur "
            "transcription intégrale et les images de leur extraction texte (OCR) "
            "ainsi que du fichier original numéroté."
        )
        doc.add_heading("Bordereau récapitulatif des pièces", level=1)
        table = doc.add_table(rows=1, cols=4)
        table.style = "Table Grid"
        c0, c1, c2, c3 = next(iter(table.rows)).cells
        c0.text, c1.text, c2.text, c3.text = (
            "N° Pièce",
            "Date",
            "Intitulé",
            "Média original joint",
        )
        for p in pieces:
            r0, r1, r2, r3 = table.add_row().cells
            r0.text, r1.text, r2.text, r3.text = (
                p["numero"],
                p["date"],
                p["intitule"],
                p["fichier_original_copie"] or "—",
            )
        for p in pieces:
            doc.add_page_break()
            h = doc.add_heading(
                f"{p['numero']} ({p['date']}) — {p['intitule']}", level=2
            )
            if h.runs:
                next(iter(h.runs)).font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
            if p["fichier_original_copie"]:
                note_p = doc.add_paragraph(
                    f"Pièce originale jointe : {p['fichier_original_copie']}"
                )
                if note_p.runs:
                    next(iter(note_p.runs)).bold = True
            if (
                p["type_media"] == "image"
                and p["chemin_original_source"]
                and os.path.isfile(p["chemin_original_source"])
            ):
                try:
                    doc.add_picture(p["chemin_original_source"], width=Inches(5.6))
                except Exception:
                    pass
            para = doc.add_paragraph(p["contenu"])
            para.style.font.size = Pt(10)
        doc.save(docx_path)

    def _populate_pieces_dir(
        self,
        pieces_sub: str,
        bordereau_csv: str,
        pieces: List[Dict[str, str]],
        copy_all_originals: bool = False,
    ) -> None:
        """
        Écrit le bordereau CSV, les transcriptions et copie les fichiers originaux.
        """
        orig_col_header: str = (
            "Fichier original joint"
            if copy_all_originals
            else "Fichier média original joint"
        )
        with open(bordereau_csv, "w", encoding="utf-8-sig", newline="") as f_csv:
            writer = csv.writer(f_csv, delimiter=";")
            writer.writerow(
                [
                    "Numéro de pièce",
                    "Période (AAAA-MM)",
                    "Type",
                    "Intitulé / Fichier source",
                    "Transcription / Texte OCR",
                    orig_col_header,
                ]
            )
            for idx, p in enumerate(pieces, start=1):
                orig_copied: str = p["fichier_original_copie"]
                src_p: str = p["chemin_original_source"]
                if (
                    copy_all_originals
                    and not orig_copied
                    and src_p
                    and os.path.isfile(src_p)
                ):
                    base_stem, orig_ext = os.path.splitext(os.path.basename(src_p))
                    clean_st: str = (
                        re.sub(r"[^\w\-. ]+", "_", base_stem).strip("_")[:42]
                        or f"Document_{idx:03d}"
                    )
                    d_tag: str = (
                        p["date"] if p["date"] != "Date non précisée" else "0000-00"
                    )
                    orig_copied = (
                        f"Piece_{idx:03d}_{d_tag}_{clean_st}_ORIGINAL{orig_ext.lower()}"
                    )
                    p["fichier_original_copie"] = orig_copied
                if orig_copied and src_p and os.path.isfile(src_p):
                    dest_orig: str = os.path.join(pieces_sub, orig_copied)
                    if self.clean_metadata:
                        MetadataCleaner.clean_file(src_p, dest_orig)
                    else:
                        shutil.copy2(src_p, dest_orig)
                writer.writerow(
                    [
                        p["numero"],
                        p["date"],
                        p["type_media"].upper(),
                        p["intitule"],
                        p["code_fichier"],
                        orig_copied or "—",
                    ]
                )
                p_path: str = os.path.join(pieces_sub, p["code_fichier"])
                with open(p_path, "w", encoding="utf-8") as f_p:
                    f_p.write(f"{p['numero']} — {p['date']} — {p['intitule']}\n")
                    if orig_copied:
                        f_p.write(f"Fichier original joint : {orig_copied}\n")
                    f_p.write("=" * 70 + "\n\n")
                    f_p.write(p["contenu"] + "\n")

    def export_lawyer_pack(self) -> Tuple[int, str]:
        """Fonction export_lawyer_pack."""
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
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(bordereau_csv, arcname="Bordereau_des_Pieces.csv")
            if os.path.isfile(docx_path):
                zf.write(docx_path, arcname="Recueil_Chronologique_Avocat.docx")
            for fn in sorted(os.listdir(pieces_sub)):
                zf.write(
                    os.path.join(pieces_sub, fn),
                    arcname=os.path.join("Pieces_Numerotees", fn),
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
        if docx is not None:
            doc_rep = docx.Document()
            if self.clean_metadata:
                doc_rep.core_properties.author = ""
                doc_rep.core_properties.last_modified_by = ""
            h_rep = doc_rep.add_heading("COMPTE-RENDU D'ANALYSE NOMINATIF", level=0)
            if h_rep.runs:
                next(iter(h_rep.runs)).font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
            for para_ln in nominative_report_text.splitlines():
                doc_rep.add_paragraph(para_ln)
            doc_rep.save(report_docx)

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
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.write(report_md, arcname="00_Compte_Rendu_IA_Nominatif.md")
                if os.path.isfile(report_docx):
                    zf.write(report_docx, arcname="00_Compte_Rendu_IA_Nominatif.docx")
                zf.write(bordereau_csv, arcname="01_Bordereau_des_Pieces.csv")
                if os.path.isfile(recueil_docx):
                    zf.write(recueil_docx, arcname="02_Recueil_Chronologique.docx")
                for fn in sorted(os.listdir(pieces_sub)):
                    zf.write(
                        os.path.join(pieces_sub, fn),
                        arcname=os.path.join("Pieces_Originales", fn),
                    )

        return len(pieces), self.export_dir, zip_path
