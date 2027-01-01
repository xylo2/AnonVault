# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Moteur de compactage intelligent des lots IA et déduplication d'historiques."""

import re
from typing import Dict, List, Optional, Set, Tuple
from doc_anonymizer.ai_compactor_rules import (
    EMAIL_HEADER_KEY_RE,
    EXTERNAL_BANNER_RE,
    LEGAL_DISCLAIMER_RE,
    OOO_HEADER_RE,
    TEAMS_MEETING_RE,
    VIVA_ENGAGE_RE,
    cap_repetitive_technical_blocks,
    compress_blank_and_duplicate_lines,
    condense_email_header_block,
)

QUOTE_SPLIT_RE = re.compile(
    r"(?m)^(?:"
    r"Le\s+.{4,70}\s+a\s+écrit\s*:|"
    r"On\s+.{4,70}\s+wrote\s*:|"
    r"-{3,}\s*(?:Message\s+d['’]origine|Original\s+Message|"
    r"Forwarded\s+message)\s*-{3,}|"
    r"(?:De|From)\s*:\s*.+\n(?:Envoyé|Sent|Date)\s*:"
    r")"
)
SIG_START_RE = re.compile(
    r"(?i)^(?:cordialement|bien\s+cordialement|salutations|best\s+regards|"
    r"kind\s+regards|sincèrement|respectueusement)\s*,?\s*$"
)


def _normalize_for_match(text: str) -> str:
    """Normalise un bloc de texte pour détecter un message parent dans le lot."""
    no_quote: str = re.sub(r"(?m)^>+\s*", "", text or "")
    return re.sub(r"\s+", " ", no_quote).strip().lower()


def extract_primary_body(text: str) -> str:
    """Extrait le corps principal d'un message (hors en-têtes et historique cité)."""
    parts = QUOTE_SPLIT_RE.split(text or "", maxsplit=1)
    primary = next(iter(parts), "")
    lines = [
        ln
        for ln in primary.splitlines()
        if not ln.lstrip().startswith(">") and not EMAIL_HEADER_KEY_RE.match(ln.strip())
    ]
    return _normalize_for_match("\n".join(lines))


def collect_parent_bodies(texts: List[str]) -> Set[str]:
    """Construit l'ensemble des corps principaux éligibles à la déduplication."""
    bodies: Set[str] = set()
    for txt in texts:
        body: str = extract_primary_body(txt)
        if len(body) >= 35:
            bodies.add(body)
    return bodies


def strip_known_email_history(text: str, known_parent_bodies: Set[str]) -> str:
    """Remplace l'historique cité si le message parent est dans le périmètre."""
    if not text or not known_parent_bodies:
        return text
    m_split = QUOTE_SPLIT_RE.search(text)
    if m_split:
        head: str = text[: m_split.start()].rstrip()
        quoted_tail: str = text[m_split.start() :]
        tail_lines: List[str] = quoted_tail.splitlines()
        body_tail: str = (
            "\n".join(tail_lines[1:]) if len(tail_lines) > 1 else quoted_tail
        )
        norm_tail: str = _normalize_for_match(body_tail)
        if len(norm_tail) >= 35 and any(
            norm_tail[:100] in parent or parent[:100] in norm_tail
            for parent in known_parent_bodies
            if len(parent) >= 35
        ):
            return f"{head}\n[Historique déjà présent dans le dossier]\n"
    out_lines: List[str] = []
    quote_buf: List[str] = []

    def _flush_quotes() -> None:
        """Évalue un bloc de lignes > pour savoir s'il est déjà présent."""
        if not quote_buf:
            return
        norm_q: str = _normalize_for_match("\n".join(quote_buf))
        if len(norm_q) >= 35 and any(
            norm_q[:100] in parent
            for parent in known_parent_bodies
            if len(parent) >= 35
        ):
            out_lines.append("[Historique déjà présent dans le dossier]")
        else:
            out_lines.extend(quote_buf)
        quote_buf.clear()

    for ln in text.splitlines():
        if ln.lstrip().startswith(">"):
            quote_buf.append(ln)
        else:
            _flush_quotes()
            out_lines.append(ln)
    _flush_quotes()
    return "\n".join(out_lines)


def _condense_signatures(
    lines: List[str], seen_signatures: Dict[str, str]
) -> List[str]:
    """Condense les signatures récurrentes après la première apparition."""
    out: List[str] = []
    idx: int = 0
    while idx < len(lines):
        ln: str = lines[idx]
        if SIG_START_RE.match(ln.strip()) and idx + 1 < len(lines):
            sig_lines: List[str] = []
            scan: int = idx + 1
            while (
                scan < len(lines)
                and len(sig_lines) < 5
                and lines[scan].strip()
                and not QUOTE_SPLIT_RE.match(lines[scan])
                and not LEGAL_DISCLAIMER_RE.search(lines[scan])
            ):
                sig_lines.append(lines[scan].strip())
                scan += 1
            if sig_lines:
                signer: str = next(iter(sig_lines))
                role_sig: str = " | ".join(sig_lines[1:3])
                prev_role = seen_signatures.get(signer)
                if prev_role is not None and prev_role == role_sig:
                    out.append(ln)
                    out.append(f"{signer} [Signature condensée]")
                    idx = scan
                    continue
                seen_signatures[signer] = role_sig
        out.append(ln)
        idx += 1
    return out


def _abbreviate_repeated_subject(hdr_line: str, seen_subjects: Set[str]) -> str:
    """Abrège l'objet dans l'en-tête condensé si le fil a déjà été vu."""
    m_s = re.search(r"Objet:\s*(.+)$", hdr_line)
    if not m_s:
        return hdr_line
    s_low: str = m_s.group(1).strip().lower()
    if s_low in seen_subjects:
        short_subj: str = m_s.group(1)[:28]
        return re.sub(r"Objet:\s*.+$", f"Objet: [Fil: {short_subj}...]", hdr_line)
    seen_subjects.add(s_low)
    return hdr_line


def _filter_headers_and_noise(
    raw_lines: List[str], seen_subjects: Set[str]
) -> List[str]:
    """Condense les en-têtes, encarts Teams et purge les mentions légales."""
    cleaned: List[str] = []
    idx: int = 0
    legal_added: bool = False
    while idx < len(raw_lines):
        ln: str = raw_lines[idx]
        if EMAIL_HEADER_KEY_RE.match(ln.strip()):
            hdr_line, idx = condense_email_header_block(raw_lines, idx)
            if hdr_line:
                cleaned.append(_abbreviate_repeated_subject(hdr_line, seen_subjects))
            continue
        if EXTERNAL_BANNER_RE.search(ln) or LEGAL_DISCLAIMER_RE.search(ln):
            if not legal_added:
                cleaned.append("[Mentions légales retirées]")
                legal_added = True
            idx += 1
            continue
        if TEAMS_MEETING_RE.search(ln):
            cleaned.append("[Encart visioconférence Teams/Meet condensé]")
            while idx < len(raw_lines) and raw_lines[idx].strip():
                idx += 1
            continue
        cleaned.append(ln)
        idx += 1
    return cleaned


def compact_single_document(
    text: str,
    known_parent_bodies: Optional[Set[str]] = None,
    seen_signatures: Optional[Dict[str, str]] = None,
    seen_subjects: Optional[Set[str]] = None,
) -> str:
    """Applique l'ensemble des règles de compactage sur une pièce pour lot IA."""
    if not text:
        return ""
    sigs: Dict[str, str] = seen_signatures if seen_signatures is not None else {}
    subjs: Set[str] = seen_subjects if seen_subjects is not None else set()
    working: str = strip_known_email_history(text, known_parent_bodies or set())
    raw_lines: List[str] = working.splitlines()
    if any(OOO_HEADER_RE.match(ln.strip()) for ln in raw_lines[:8]):
        first_hdr = next(
            (ln.strip() for ln in raw_lines[:8] if OOO_HEADER_RE.match(ln.strip())),
            "Absence automatique",
        )
        return f"[{first_hdr} — Détails d'absence condensés]\n"
    if any(VIVA_ENGAGE_RE.search(ln) for ln in raw_lines[:12]):
        kept_viva = [ln.strip() for ln in raw_lines if ln.strip()][:4]
        joined_viva: str = "\n".join(kept_viva)
        return f"[Notification Viva Engage / Sondage condensée]\n{joined_viva}\n"
    cleaned: List[str] = _filter_headers_and_noise(raw_lines, subjs)
    cleaned = _condense_signatures(cleaned, sigs)
    cleaned = cap_repetitive_technical_blocks(cleaned)
    cleaned = compress_blank_and_duplicate_lines(cleaned)
    return "\n".join(cleaned).strip() + "\n"


def compact_documents_in_scope(
    docs: List[Tuple[str, str]],
) -> List[Tuple[str, str]]:
    """Compacte une liste de (piece_id, texte) en partageant le contexte du lot."""
    parent_bodies: Set[str] = collect_parent_bodies([txt for _, txt in docs])
    seen_sigs: Dict[str, str] = {}
    seen_subjs: Set[str] = set()
    return [
        (pid, compact_single_document(txt, parent_bodies, seen_sigs, seen_subjs))
        for pid, txt in docs
    ]
