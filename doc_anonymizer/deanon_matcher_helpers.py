# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Motifs regex et recherche de candidats pour la désanonymisation."""

import re
from typing import Any, Callable, Iterable, List, Tuple

_NUMBERED_TAGS = (
    "LIEU|ADRESSE|ETABLISSEMENT|DATE|DATE_TITRE|IBAN|BIC|ID_FISCAL|ID_FT|ID_CAF|"
    "ID_CNI_PERMIS|REF_BANCAIRE_TX|ID_REUNION|PLAQUE_IMMAT|CODE_ACCES|REF_ADMIN|"
    "NUM_SECU|MRZ_IDENTITE"
)
_TITLES = (
    r"Dr\.?|Docteur|Pr\.?|Professeur|Mme\.?|Madame|Mlle\.?|Mademoiselle|"
    r"M\.|Mr\.?|Monsieur"
)
_WORD_CAP = (
    r"[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ][a-zéèêëàâäîïôöùûüç]+"
    r"(?:-[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ][a-zéèêëàâäîïôöùûüç]+)?"
)
_INITIALS = r"[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]\.(?:\s*[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]\.)*"
_EXTS = r"txt|pdf|docx?|odt|rtf|xlsx?|pptx?|mp3|wav|m4a|jpg|jpeg|png"

GENERIC_TOKEN_RE = re.compile(
    r"\b(?:EMAIL|TEL|Contact_Mail|Contact_Tel|AUTRE|PERSONNAGE)_[A-Za-z0-9_]+\b"
    r"|\[JOUR_MOIS_MASQUES\]/(?:19|20)\d{2}"
    rf"|\[(?:{_NUMBERED_TAGS})_\d+\]"
    r"|\[[A-Z_]+_MASQU[A-Z_]*\]"
)
TITLE_INITIAL_RE = re.compile(rf"\b(?:{_TITLES})\s+(?:{_WORD_CAP}\s+)?{_INITIALS}")
INITIAL_PAIR_RE = re.compile(rf"\b({_WORD_CAP})\s+({_INITIALS})")
DOC_REF_RE = re.compile(
    rf"(?:\bPIECE_\d+\b"
    rf"|(?:extracted_texts|transcriptions)[\\/][^\s`\"'<>|;*?\r\n]+?\.(?:{_EXTS})"
    rf"|[A-Za-zÀ-ÿ0-9_.\-()]+?\.(?:{_EXTS}))",
    re.IGNORECASE,
)
TITLE_PREFIXES: Tuple[str, ...] = (
    "dr.",
    "dr",
    "docteur",
    "pr.",
    "pr",
    "professeur",
    "mme.",
    "mme",
    "madame",
    "mlle.",
    "mlle",
    "mademoiselle",
    "m.",
    "mr.",
    "mr",
    "monsieur",
)


def match_people_by_initial(
    all_people: Iterable[str],
    all_surnames: Iterable[str],
    title_prefix: str,
    first_given: str,
    last_initial: str,
    add_fn: Callable[[str], None],
) -> None:
    """Ajoute les identités et noms compatibles avec un prénom et une initiale."""
    sorted_people: List[str] = sorted(all_people)
    exact_matches: List[str] = []
    for person in sorted_people:
        p_parts: List[str] = [p for p in person.split() if p]
        if not p_parts:
            continue
        p_first, p_last = next(iter(p_parts)).lower(), p_parts[-1]
        same_first: bool = bool(first_given) and p_first == first_given
        same_init: bool = bool(last_initial) and p_last.upper().startswith(last_initial)
        if first_given and last_initial and same_first and same_init:
            exact_matches.append(
                f"{title_prefix} {person}".strip() if title_prefix else person
            )
    if len(exact_matches) == 1:
        add_fn(exact_matches[0])
        return
    for person in sorted_people:
        p_parts = [p for p in person.split() if p]
        if not p_parts:
            continue
        p_first, p_last = next(iter(p_parts)).lower(), p_parts[-1]
        same_first = bool(first_given) and p_first == first_given
        same_init = bool(last_initial) and p_last.upper().startswith(last_initial)
        if (same_first and same_init) or same_first or (not first_given and same_init):
            add_fn(f"{title_prefix} {person}".strip() if title_prefix else person)
            if not first_given and same_init:
                add_fn(f"{title_prefix} {p_last}".strip() if title_prefix else p_last)
    if not first_given and last_initial:
        for sur in sorted(all_surnames):
            if sur.upper().startswith(last_initial):
                add_fn(f"{title_prefix} {sur}".strip() if title_prefix else sur)
    if first_given:
        for person in sorted_people:
            if first_given in person.lower():
                add_fn(f"{title_prefix} {person}".strip() if title_prefix else person)


def looks_like_anonymized_doc_ref(ref_str: str) -> bool:
    """Indique si une référence documentaire contient des marqueurs anonymisés."""
    low: str = ref_str.lower()
    if re.fullmatch(r"piece_\d+", low):
        return True
    if low.startswith(
        (
            "extracted_texts/",
            "extracted_texts\\",
            "transcriptions/",
            "transcriptions\\",
        )
    ):
        return True
    if any(tag in ref_str for tag in ("_MASQU", "EMAIL_", "TEL_", "Contact_")):
        return True
    return bool(re.search(r"(?:^|[_\-\s])[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]\.(?=[_\-\s.])", ref_str))


def extract_snippet(text: str, pos: int, length: int, radius: int = 45) -> str:
    """Extrait un aperçu contextuel autour d'une occurrence détectée."""
    start: int = max(0, pos - radius)
    end: int = min(len(text), pos + length + radius)
    snippet: str = text[start:end].replace("\n", " ").strip()
    return f"...{snippet}..." if (start > 0 or end < len(text)) else snippet


def build_proposal_entry(
    text: str,
    token: str,
    pos: int,
    cands: List[Tuple[str, str]],
    status_hint: str,
    all_choices: List[str],
) -> dict[str, Any]:
    """Construit une entrée de proposition de désanonymisation."""
    first_pair = next(iter(cands), ("", ""))
    best_val, source_lbl = first_pair if first_pair else ("", status_hint)
    unique_choices: List[str] = list(dict.fromkeys(all_choices))
    if not best_val and len(unique_choices) == 1:
        best_val = unique_choices[0]
        source_lbl = "Correspondance unique"
    is_unique: bool = bool(best_val) and len(cands) <= 1 and len(unique_choices) <= 1
    if is_unique:
        unique_choices = [best_val]
    status: str = (
        f"Ambigu ({len(cands)} correspondances)"
        if len(cands) > 1
        else (
            f"Correspondance unique ({source_lbl})"
            if is_unique
            else (
                f"{len(unique_choices)} choix probable(s)"
                if unique_choices
                else "À compléter manuellement"
            )
        )
    )
    return {
        "token": token,
        "proposed": best_val,
        "alternatives": [] if is_unique else unique_choices,
        "status": status,
        "count": 1,
        "context": extract_snippet(text, pos, len(token)),
        "apply": bool(best_val),
    }
