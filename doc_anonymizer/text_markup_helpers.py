# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Conversion HTML, WebVTT et règles contacts pour DocumentTextUtils."""

import html as html_lib
import re
from typing import Callable, Dict, List, Set, Tuple


def html_fragment_to_plain_text(
    html_content: str, clean_fn: Callable[[str], str]
) -> str:
    """Convertit un fragment HTML Teams/Messenger en texte brut lisible."""
    if not html_content:
        return ""

    def _preserve_at(m: re.Match) -> str:
        """Préserve l'adresse e-mail d'une mention <at>."""
        attrs, inner = m.group(1) or "", m.group(2) or ""
        m_mail = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", attrs)
        return f"@{inner} ({m_mail.group(0)})" if m_mail else f"@{inner}"

    txt: str = re.sub(r"(?is)<at\b([^>]*)>(.*?)</at>", _preserve_at, html_content)
    txt = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", txt)
    txt = re.sub(r"(?i)<br\s*/?>", "\n", txt)
    txt = re.sub(r"(?i)</(?:p|div|li|tr|h[1-6])>", "\n", txt)
    return clean_fn(html_lib.unescape(re.sub(r"<[^>]+>", " ", txt)))


def parse_webvtt_dialogue(content: str) -> str:
    """Convertit une transcription WebVTT Teams en dialogue horodaté."""
    if not content:
        return ""
    lines: List[str] = list()
    cur_ts: str = ""
    for raw_ln in content.splitlines():
        ln: str = raw_ln.strip()
        if not ln or ln == "WEBVTT" or ln.isdigit():
            continue
        if "-->" in ln:
            start_s: str = next(iter(ln.split("-->", 1)), "").strip()
            parts: List[str] = next(iter(re.split(r"[.,]", start_s)), "").split(":")
            it_p = iter(parts)
            if len(parts) == 2:
                cur_ts = f"00:{next(it_p).zfill(2)}:{next(it_p).zfill(2)}"
            elif len(parts) == 3:
                p0, p1, p2 = next(it_p), next(it_p), next(it_p)
                cur_ts = f"{p0.zfill(2)}:{p1.zfill(2)}:{p2.zfill(2)}"
            else:
                cur_ts = ""
            continue
        v_m = re.match(r"^<v\s+([^>]+)>(.*?)(?:</v>)?$", ln)
        prefix: str = f"[{cur_ts}] " if cur_ts else ""
        if v_m:
            clean_v = re.sub(r"<[^>]+>", "", v_m.group(2)).strip()
            lines.append(f"{prefix}{v_m.group(1).strip()} : {clean_v}")
        elif clean_msg := re.sub(r"<[^>]+>", "", ln).strip():
            lines.append(f"{prefix}{clean_msg}")
    return "\n".join(lines)


def load_filter_contact_rules(
    file_path: str, resolve_fn: Callable[[str, str], Tuple[str, str, str]]
) -> Tuple[Dict[str, str], Set[str]]:
    """Charge un fichier de règles Cible = Alias sous forme (mapping, aliases)."""
    mapping: Dict[str, str] = {}
    aliases: Set[str] = set()
    if not file_path:
        return mapping, aliases
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f_in:
            for raw_ln in f_in:
                ln: str = raw_ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k_raw, v_alias, norm_id = resolve_fn(*ln.split("=", 1))
                    if k_raw and v_alias:
                        aliases.add(v_alias)
                        if norm_id:
                            mapping[norm_id] = v_alias
    except OSError:
        pass
    return mapping, aliases
