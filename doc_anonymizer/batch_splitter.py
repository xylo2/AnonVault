# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Découpage intelligent des pièces anonymisées selon un budget de tokens."""

import os
import re
from typing import List

CHARS_PER_TOKEN: int = 4

_MSG_BOUNDARY_RE = re.compile(
    r"(?m)^(?="
    r"(?:De|From|Expéditeur)\s*:|"
    r"---\s*(?:E-mail|Message|SMS|Appel)|"
    r"\[\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|\[\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}[,\s]+\d{1,2}:\d{2}"
    r")"
)


def estimate_tokens(text: str) -> int:
    """Estime le volume en tokens d'un texte (~4 caractères par token)."""
    if not text:
        return 0
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


def tokens_to_max_bytes(max_tokens: int) -> int:
    """Convertit un budget en tokens en plafond approximatif d'octets UTF-8."""
    return max(16384, int(max_tokens) * CHARS_PER_TOKEN)


def format_source_header(anon_header_path: str, part_label: str = "") -> str:
    """Construit l'en-tête normalisé d'une pièce anonymisée."""
    suffix: str = f" ({part_label})" if part_label else ""
    bar: str = "#" * 72
    return f"\n{bar}\n# SOURCE TRANSCRIPTION : {anon_header_path}{suffix}\n{bar}\n"


def _split_oversized_segment(segment: str, max_chars: int) -> List[str]:
    """Découpe un segment trop long sur les sauts de ligne ou espaces."""
    if len(segment) <= max_chars:
        return [segment]
    pieces: List[str] = []
    remaining: str = segment
    while len(remaining) > max_chars:
        cut: int = remaining.rfind("\n", 0, max_chars)
        if cut < max_chars // 3:
            cut = remaining.rfind(" ", 0, max_chars)
        if cut < max_chars // 3:
            cut = max_chars
        pieces.append(remaining[:cut].rstrip() + "\n")
        remaining = remaining[cut:].lstrip("\n")
    if remaining:
        pieces.append(remaining)
    return pieces


def _extract_atomic_units(body: str, max_chars: int) -> List[str]:
    """Découpe un corps de texte par messages/e-mails puis par paragraphes."""
    raw_units: List[str] = [u for u in _MSG_BOUNDARY_RE.split(body) if u and u.strip()]
    if len(raw_units) <= 1:
        raw_units = [p + "\n\n" for p in body.split("\n\n") if p.strip()]
    units: List[str] = []
    for unit in raw_units or [body]:
        if len(unit) <= max_chars:
            units.append(unit)
        else:
            units.extend(_split_oversized_segment(unit, max_chars))
    return units


def split_document_into_blocks(
    anon_text: str, anon_header_path: str, max_tokens: int
) -> List[str]:
    """
    Scinde une pièce en blocs respectant le budget de tokens sans couper un échange.
    """
    clean_body: str = anon_text.rstrip() + "\n"
    single_header: str = format_source_header(anon_header_path)
    single_block: str = f"{single_header}{clean_body}"
    budget: int = max(4000, int(max_tokens))
    if estimate_tokens(single_block) <= budget:
        return [single_block]

    header_reserve: int = len(format_source_header(anon_header_path, "partie 99/99"))
    max_body_chars: int = max(2000, budget * CHARS_PER_TOKEN - header_reserve)
    units: List[str] = _extract_atomic_units(clean_body, max_body_chars)

    chunks: List[str] = []
    current: List[str] = []
    current_len: int = 0
    for unit in units:
        if current and current_len + len(unit) > max_body_chars:
            chunks.append("".join(current).rstrip() + "\n")
            current = [unit]
            current_len = len(unit)
        else:
            current.append(unit)
            current_len += len(unit)
    if current:
        chunks.append("".join(current).rstrip() + "\n")

    total: int = len(chunks)
    if total <= 1:
        return [single_block]
    blocks: List[str] = []
    for idx, chunk_body in enumerate(chunks, start=1):
        hdr: str = format_source_header(anon_header_path, f"partie {idx}/{total}")
        blocks.append(f"{hdr}{chunk_body}")
    return blocks


def summarize_batch_folders(results_dir: str) -> List[dict]:
    """Inventorie les répertoires batch_XX existants avec fichiers et tokens estimés."""
    if not results_dir or not os.path.isdir(results_dir):
        return []
    batches: List[dict] = []
    for name in sorted(os.listdir(results_dir)):
        folder_path: str = os.path.join(results_dir, name)
        if not name.startswith("batch_") or not os.path.isdir(folder_path):
            continue
        txt_files: List[str] = sorted(
            f for f in os.listdir(folder_path) if f.lower().endswith(".txt")
        )
        total_tokens: int = 0
        for fname in txt_files:
            fpath: str = os.path.join(folder_path, fname)
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f_in:
                    total_tokens += estimate_tokens(f_in.read())
            except OSError:
                continue
        batches.append(
            {
                "name": name,
                "path": folder_path,
                "file_count": len(txt_files),
                "tokens": total_tokens,
            }
        )
    return batches
