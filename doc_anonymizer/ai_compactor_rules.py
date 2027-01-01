# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Règles unitaires de compactage des courriels, signatures et listes techniques."""

import re
from typing import List, Tuple

EXTERNAL_BANNER_RE = re.compile(
    r"(?i)^(?:\[?\s*external\b|"
    r"attention\s*:.*(?:expéditeur|courriel|message).*(?:externe|extérieur)|"
    r"caution\s*:.*external\s+sender|"
    r"ce\s+message\s+provient\s+de\s+l['’]extérieur)"
)
LEGAL_DISCLAIMER_RE = re.compile(
    r"(?i)(?:conformément\s+au\s+règlement\s+\(ue\)\s+2016/679|"
    r"protection\s+des\s+données|"
    r"ce\s+message\s+et\s+toutes\s+les\s+pièces\s+jointes\s+sont\s+confidentiels|"
    r"this\s+e-?mail\s+and\s+any\s+attachments\s+are\s+confidential|"
    r"pour\s+vous\s+désabonner|se\s+désinscrire|unsubscribe\s+here|"
    r"n['’]imprimez\s+ce\s+courriel\s+que\s+si\s+nécessaire)"
)
OOO_HEADER_RE = re.compile(
    r"(?i)^(?:objet|subject)\s*:\s*(?:réponse\s+automatique|automatic\s+reply|"
    r"absence\s+du\s+bureau|out\s+of\s+office|congés)\b"
)
VIVA_ENGAGE_RE = re.compile(
    r"(?i)(?:viva\s+engage|yammer|a\s+publié\s+dans\s+la\s+communauté|"
    r"nouveau\s+sondage\s+dans)"
)
TEAMS_MEETING_RE = re.compile(
    r"(?i)(?:rejoindre\s+la\s+réunion\s+microsoft\s+teams|"
    r"join\s+microsoft\s+teams\s+meeting|"
    r"id\s+de\s+la\s+réunion\s*:|code\s+secret\s*:|meet\.google\.com/)"
)
TECH_LINE_RE = re.compile(
    r"^(?:\s*[\[{].*[\]}],?\s*|\s*[A-Z0-9_./:-]{4,}\s*[:=]\s*\S+|"
    r"\s*\d{4}-\d{2}-\d{2}[T\s]\d{2}:\d{2}.*)$"
)
EMAIL_HEADER_KEY_RE = re.compile(
    r"^(De|From|Expéditeur|À|To|Destinataire|Cc|Cci|Bcc|"
    r"Date|Envoyé|Sent|Objet|Subject)\s*:\s*(.*)$",
    re.IGNORECASE,
)


def simplify_recipient_list(raw_recipients: str) -> str:
    """Ne conserve que Nom / Prénom des destinataires sans org ni e-mail."""
    cleaned: str = re.sub(r"<[^>]+>", "", raw_recipients or "")
    cleaned = re.sub(r"\([^)]*\)", "", cleaned)
    cleaned = re.sub(r"\b(?:EMAIL|Contact_Mail)_[A-Za-z0-9_]+\b", "", cleaned)
    parts: List[str] = []
    for chunk in re.split(r"[;,]+", cleaned):
        name: str = re.sub(r"\s+", " ", chunk).strip(" \"'")
        if name and name not in parts:
            parts.append(name)
    return ", ".join(parts) if parts else "Destinataire masqué"


def condense_email_header_block(lines: List[str], start_idx: int) -> Tuple[str, int]:
    """Condense un bloc d'en-têtes e-mail consécutifs en une seule ligne."""
    meta: dict[str, str] = {}
    idx: int = start_idx
    while idx < len(lines):
        ln: str = lines[idx].strip()
        if not ln:
            idx += 1
            break
        m_hdr = EMAIL_HEADER_KEY_RE.match(ln)
        if not m_hdr:
            break
        key_low: str = m_hdr.group(1).lower()
        val: str = m_hdr.group(2).strip()
        if key_low in {"de", "from", "expéditeur"}:
            meta["from"] = simplify_recipient_list(val)
        elif key_low in {"à", "to", "destinataire"}:
            meta["to"] = simplify_recipient_list(val)
        elif key_low in {"cc", "cci", "bcc"}:
            meta["cc"] = simplify_recipient_list(val)
        elif key_low in {"date", "envoyé", "sent"}:
            meta["date"] = val
        elif key_low in {"objet", "subject"}:
            meta["subj"] = re.sub(r"^(?:(?:re|tr|fwd|fw)\s*:\s*)+", "", val, flags=re.I)
        idx += 1
    parts: List[str] = []
    if meta.get("date"):
        parts.append(f"[{meta['date']}]")
    if meta.get("from"):
        parts.append(f"De: {meta['from']}")
    if meta.get("to"):
        parts.append(f"À: {meta['to']}")
    if meta.get("cc"):
        parts.append(f"Cc: {meta['cc']}")
    if meta.get("subj"):
        parts.append(f"Objet: {meta['subj']}")
    return " | ".join(parts), idx


def cap_repetitive_technical_blocks(lines: List[str]) -> List[str]:
    """Plafonne aux 10 premières lignes tout bloc technique > 15 lignes."""
    out: List[str] = []
    run: List[str] = []

    def _flush_run() -> None:
        """Vide le tampon de lignes techniques en appliquant le plafond."""
        if len(run) > 15:
            out.extend(run[:10])
            out.append(f"[... {len(run) - 10} lignes techniques masquées ...]")
        else:
            out.extend(run)
        run.clear()

    for ln in lines:
        if ln.strip() and TECH_LINE_RE.match(ln):
            run.append(ln)
        else:
            if run:
                _flush_run()
            out.append(ln)
    if run:
        _flush_run()
    return out


def compress_blank_and_duplicate_lines(lines: List[str]) -> List[str]:
    """Réduit les lignes vides multiples et regroupe les répétitions courtes."""
    out: List[str] = []
    prev_norm: str = ""
    repeat_cnt: int = 0
    for raw_ln in lines:
        ln: str = raw_ln.rstrip()
        if not ln.strip():
            if repeat_cnt > 1:
                out.append(f"[Ligne répétée {repeat_cnt} fois]")
            prev_norm = ""
            repeat_cnt = 0
            if out and out[-1] != "":
                out.append("")
            continue
        if ln == prev_norm and len(ln) <= 160:
            repeat_cnt += 1
            continue
        if repeat_cnt > 1:
            out.append(f"[Ligne répétée {repeat_cnt} fois]")
        out.append(ln)
        prev_norm = ln
        repeat_cnt = 1
    if repeat_cnt > 1:
        out.append(f"[Ligne répétée {repeat_cnt} fois]")
    return out
