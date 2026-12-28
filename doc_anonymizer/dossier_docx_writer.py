# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Génération des fichiers Word, bordereaux CSV et archives ZIP du dossier."""

import csv
import os
import re
import shutil
from typing import Dict, List
import zipfile
from doc_anonymizer.metadata_cleaner import MetadataCleaner

try:
    import docx
    from docx.shared import Inches, Pt, RGBColor
except ImportError:
    docx = None  # type: ignore[assignment]


def write_recueil_docx(
    docx_path: str, pieces: List[Dict[str, str]], clean_metadata: bool = True
) -> None:
    """Écrit le recueil chronologique Word des pièces retenues."""
    if docx is None:
        return
    doc = docx.Document()
    if clean_metadata:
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
    _append_docx_summary_table(doc, pieces)
    for piece in pieces:
        _append_docx_piece_section(doc, piece)
    doc.save(docx_path)


def _append_docx_summary_table(doc: object, pieces: List[Dict[str, str]]) -> None:
    """Ajoute le tableau récapitulatif des pièces en tête du document Word."""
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
    for piece in pieces:
        r0, r1, r2, r3 = table.add_row().cells
        r0.text, r1.text, r2.text, r3.text = (
            piece["numero"],
            piece["date"],
            piece["intitule"],
            piece["fichier_original_copie"] or "—",
        )


def _append_docx_piece_section(doc: object, piece: Dict[str, str]) -> None:
    """Ajoute une section paginée avec image et texte pour une pièce."""
    doc.add_page_break()
    heading = doc.add_heading(
        f"{piece['numero']} ({piece['date']}) — {piece['intitule']}", level=2
    )
    if heading.runs:
        next(iter(heading.runs)).font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    if piece["fichier_original_copie"]:
        note_p = doc.add_paragraph(
            f"Pièce originale jointe : {piece['fichier_original_copie']}"
        )
        if note_p.runs:
            next(iter(note_p.runs)).bold = True
    src_path: str = piece["chemin_original_source"]
    if piece["type_media"] == "image" and src_path and os.path.isfile(src_path):
        try:
            doc.add_picture(src_path, width=Inches(5.6))
        except Exception:
            pass
    para = doc.add_paragraph(piece["contenu"])
    para.style.font.size = Pt(10)


def write_nominative_report_docx(
    docx_path: str, nominative_report_text: str, clean_metadata: bool = True
) -> None:
    """Écrit le compte-rendu d'analyse IA désanonymisé au format Word."""
    if docx is None:
        return
    doc_rep = docx.Document()
    if clean_metadata:
        doc_rep.core_properties.author = ""
        doc_rep.core_properties.last_modified_by = ""
    h_rep = doc_rep.add_heading("COMPTE-RENDU D'ANALYSE NOMINATIF", level=0)
    if h_rep.runs:
        next(iter(h_rep.runs)).font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    for para_ln in nominative_report_text.splitlines():
        doc_rep.add_paragraph(para_ln)
    doc_rep.save(docx_path)


def populate_pieces_directory(
    pieces_sub: str,
    bordereau_csv: str,
    pieces: List[Dict[str, str]],
    copy_all_originals: bool = False,
    clean_metadata: bool = True,
) -> None:
    """Écrit le bordereau CSV, les transcriptions et copie les originaux."""
    header: str = (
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
                header,
            ]
        )
        for idx, piece in enumerate(pieces, start=1):
            _write_single_piece_files(
                writer, pieces_sub, idx, piece, copy_all_originals, clean_metadata
            )


def _write_single_piece_files(
    writer: csv.writer,
    pieces_sub: str,
    idx: int,
    piece: Dict[str, str],
    copy_all_originals: bool,
    clean_metadata: bool,
) -> None:
    """Copie l'original d'une pièce, écrit son texte et ajoute sa ligne CSV."""
    orig_copied: str = piece["fichier_original_copie"]
    src_p: str = piece["chemin_original_source"]
    if copy_all_originals and not orig_copied and src_p and os.path.isfile(src_p):
        base_stem, orig_ext = os.path.splitext(os.path.basename(src_p))
        clean_st: str = (
            re.sub(r"[^\w\-. ]+", "_", base_stem).strip("_")[:42]
            or f"Document_{idx:03d}"
        )
        d_tag: str = (
            piece["date"] if piece["date"] != "Date non précisée" else "0000-00"
        )
        orig_copied = f"Piece_{idx:03d}_{d_tag}_{clean_st}_ORIGINAL{orig_ext.lower()}"
        piece["fichier_original_copie"] = orig_copied
    if orig_copied and src_p and os.path.isfile(src_p):
        dest_orig: str = os.path.join(pieces_sub, orig_copied)
        if clean_metadata:
            MetadataCleaner.clean_file(src_p, dest_orig)
        else:
            shutil.copy2(src_p, dest_orig)
    writer.writerow(
        [
            piece["numero"],
            piece["date"],
            piece["type_media"].upper(),
            piece["intitule"],
            piece["code_fichier"],
            orig_copied or "—",
        ]
    )
    p_path: str = os.path.join(pieces_sub, piece["code_fichier"])
    with open(p_path, "w", encoding="utf-8") as f_p:
        f_p.write(f"{piece['numero']} — {piece['date']} — {piece['intitule']}\n")
        if orig_copied:
            f_p.write(f"Fichier original joint : {orig_copied}\n")
        f_p.write("=" * 70 + "\n\n")
        f_p.write(piece["contenu"] + "\n")


def build_dossier_zip(
    zip_path: str, named_files: List[tuple], pieces_dir: str, pieces_arc_dir: str
) -> None:
    """Assemble l'archive ZIP finale du Pack Avocat ou du Dossier Complet."""
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for disk_path, arc_name in named_files:
            if disk_path and os.path.isfile(disk_path):
                zf.write(disk_path, arcname=arc_name)
        for fn in sorted(os.listdir(pieces_dir)):
            zf.write(
                os.path.join(pieces_dir, fn),
                arcname=os.path.join(pieces_arc_dir, fn),
            )
