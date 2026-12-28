# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Collecte, résolution chronologique et formatage des pièces du dossier."""

import json
import os
import re
from typing import Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.text_utils import DocumentTextUtils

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


def load_source_lookup(
    mapping_file: str, sources_dir: str
) -> Tuple[Dict[str, str], Dict[str, str]]:
    """Construit les tables de correspondance extrait/nom -> source originale."""
    ext_to_orig: Dict[str, str] = {}
    stem_to_orig: Dict[str, str] = {}
    if os.path.isfile(mapping_file):
        try:
            with open(mapping_file, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
            files_map = (
                payload.get("files", payload) if isinstance(payload, dict) else {}
            )
            if isinstance(files_map, dict):
                for meta in files_map.values():
                    if not isinstance(meta, dict):
                        continue
                    ext_f: str = str(meta.get("extracted_file") or "").strip()
                    orig_f: str = str(meta.get("original_source_file") or "").strip()
                    if ext_f and orig_f and os.path.isfile(orig_f):
                        ext_to_orig[os.path.normpath(ext_f).lower()] = orig_f
        except Exception:
            pass
    if os.path.isdir(sources_dir):
        for root_p, _, files in os.walk(sources_dir):
            for fn in sorted(files):
                if fn.startswith("."):
                    continue
                full_p: str = os.path.normpath(os.path.join(root_p, fn))
                stem_low, _ = os.path.splitext(fn.lower())
                stem_to_orig.setdefault(stem_low, full_p)
    return ext_to_orig, stem_to_orig


def detect_media_kind(orig_path: str, sub_category: str) -> str:
    """Détermine le type de média (audio, image ou document)."""
    ext: str = os.path.splitext(orig_path)[-1].lower() if orig_path else ""
    cat_low: str = (sub_category or "").lower()
    if ext in AUDIO_EXTS or cat_low in {"audio", "videos"}:
        return "audio"
    if ext in IMAGE_EXTS or cat_low == "images":
        return "image"
    return "document"


def resolve_piece_date(parent_period: str, filename: str, body: str) -> str:
    """Détermine la période AAAA-MM fiable d'une pièce."""
    m_folder = MONTH_RE.search(parent_period or "")
    if m_folder:
        return m_folder.group(1).replace("/", "-")
    from_fn: Optional[str] = DocumentTextUtils.detect_period_in_text(filename)
    if from_fn:
        return from_fn
    from_body: Optional[str] = DocumentTextUtils.detect_period_in_text(body[:800])
    if from_body:
        return from_body
    m_fallback = MONTH_RE.search(filename)
    return m_fallback.group(1).replace("/", "-") if m_fallback else "0000-00"


def collect_from_transcriptions(
    transcriptions_dir: str,
    selected_files: Optional[Set[str]],
    ext_to_orig: Dict[str, str],
    stem_to_orig: Dict[str, str],
    matches_date_fn: Callable[[str], bool],
) -> List[Tuple[str, str, str, str, str]]:
    """Collecte les pièces éligibles depuis extracted_texts/."""
    entries: List[Tuple[str, str, str, str, str]] = []
    if not os.path.isdir(transcriptions_dir):
        return entries
    for root_p, _, files in os.walk(transcriptions_dir):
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
            if selected_files is not None and full_txt.lower() not in selected_files:
                continue
            try:
                with open(full_txt, "r", encoding="utf-8", errors="replace") as f:
                    body: str = f.read().strip()
            except OSError:
                continue
            if not body:
                continue
            date_tag: str = resolve_piece_date(parent_period, fn, body)
            if not matches_date_fn(date_tag):
                continue
            stem_low, _ = os.path.splitext(fn.lower())
            orig_path: str = ext_to_orig.get(full_txt.lower()) or stem_to_orig.get(
                stem_low, ""
            )
            media_kind: str = detect_media_kind(orig_path, sub_cat)
            title: str = os.path.basename(orig_path) if orig_path else fn
            entries.append((date_tag, title, body, orig_path, media_kind))
    return entries


def collect_from_results_fallback(
    results_dir: str,
    selected_files: Optional[Set[str]],
    matches_date_fn: Callable[[str], bool],
) -> List[Tuple[str, str, str, str, str]]:
    """Collecte les pièces depuis les lots anonymisés si aucune extraction."""
    entries: List[Tuple[str, str, str, str, str]] = []
    if selected_files is not None or not os.path.isdir(results_dir):
        return entries
    for root_p, _, files in os.walk(results_dir):
        for fn in sorted(files):
            if not fn.lower().endswith(".txt"):
                continue
            try:
                with open(
                    os.path.join(root_p, fn), "r", encoding="utf-8", errors="replace"
                ) as f:
                    content: str = f.read()
            except OSError:
                continue
            matches = list(HEADER_RE.finditer(content))
            if not matches:
                d_tag: str = resolve_piece_date("", fn, content)
                if matches_date_fn(d_tag):
                    entries.append((d_tag, fn, content.strip(), "", "document"))
                continue
            for idx, match in enumerate(matches):
                src_label: str = match.group(1).strip()
                end_pos: int = (
                    matches[idx + 1].start() if idx + 1 < len(matches) else len(content)
                )
                body_part: str = content[match.end() : end_pos].strip()
                if not body_part:
                    continue
                d_tag = resolve_piece_date("", src_label, body_part)
                if matches_date_fn(d_tag):
                    entries.append((d_tag, src_label, body_part, "", "document"))
    return entries


def format_piece_record(
    num: int,
    date_tag: str,
    title_lbl: str,
    body: str,
    orig_path: str,
    media_kind: str,
) -> Dict[str, str]:
    """Construit le dictionnaire normalisé d'une pièce numérotée."""
    base_stem, _ = os.path.splitext(os.path.basename(title_lbl))
    clean_stem: str = (
        re.sub(r"[^\w\-. ]+", "_", base_stem).strip("_") or f"Document_{num:03d}"
    )[:42]
    suffix: str = (
        "_TRANSCRIPTION.txt"
        if media_kind == "audio"
        else ("_OCR.txt" if media_kind == "image" else ".txt")
    )
    txt_filename: str = f"Piece_{num:03d}_{date_tag}_{clean_stem}{suffix}"
    orig_copy_name: str = ""
    if orig_path and os.path.isfile(orig_path) and media_kind in {"audio", "image"}:
        orig_ext: str = os.path.splitext(orig_path)[-1].lower()
        orig_copy_name = f"Piece_{num:03d}_{date_tag}_{clean_stem}_ORIGINAL{orig_ext}"
    return {
        "numero": f"Pièce n°{num:03d}",
        "code_fichier": txt_filename,
        "fichier_original_copie": orig_copy_name,
        "chemin_original_source": orig_path,
        "type_media": media_kind,
        "date": date_tag if date_tag != "0000-00" else "Date non précisée",
        "intitule": title_lbl,
        "contenu": body,
    }
