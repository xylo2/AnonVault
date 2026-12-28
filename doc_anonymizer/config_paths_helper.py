# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Résolution des chemins et chargement des listes externes de configuration."""

import configparser
import os
import re
import secrets
from typing import Dict, List, Optional, Pattern, Set
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path
from doc_anonymizer.text_utils import DocumentTextUtils

ensure_sibling_path("TextAnonymizer")
from text_anonymizer.config import AnonymizerConfig as _CoreAnonConfig  # noqa: E402

_DEFAULT_LEXICONS: Dict[str, str] = {}


def get_shared_lexicon_path(key: str) -> str:
    """Retourne le chemin d'un lexique embarqué dans text_anonymizer."""
    if not _DEFAULT_LEXICONS:
        core_cfg = _CoreAnonConfig()
        _DEFAULT_LEXICONS["first_names_file"] = core_cfg.first_names_file
        _DEFAULT_LEXICONS["locations_file"] = core_cfg.locations_file
        _DEFAULT_LEXICONS["surname_collisions_file"] = core_cfg.surname_collisions_file
        _DEFAULT_LEXICONS["excluded_words_file"] = core_cfg.excluded_words_file
    return _DEFAULT_LEXICONS.get(key, "")


def resolve_ini_path(
    parser: configparser.ConfigParser,
    base_dir: str,
    section: str,
    key: str,
    default: str,
) -> str:
    """Résout un chemin déclaré dans le fichier INI relativement à base_dir."""
    raw_val: str = parser.get(section, key, fallback=default).strip()
    resolved: str = (
        os.path.normpath(raw_val)
        if os.path.isabs(raw_val)
        else os.path.normpath(os.path.join(base_dir, raw_val))
    )
    if key in {
        "first_names_file",
        "locations_file",
        "surname_collisions_file",
        "excluded_words_file",
    } and not os.path.exists(resolved):
        shared_p: str = get_shared_lexicon_path(key)
        if shared_p and os.path.exists(shared_p):
            return os.path.normpath(shared_p)
    return resolved


def load_or_create_secret_salt(parser: configparser.ConfigParser, base_dir: str) -> str:
    """Charge le sel cryptographique du dossier ou le génère s'il est absent."""
    ini_salt: str = parser.get("anonymization", "secret_salt", fallback="").strip()
    if ini_salt and ini_salt != "REMPLACER_PAR_UNE_CHAINE_ALEATOIRE_UNIQUE":
        return ini_salt
    salt_file: str = os.path.join(base_dir, ".secret_salt")
    if os.path.exists(salt_file):
        with open(salt_file, "r", encoding="utf-8") as f:
            existing: str = f.read().strip()
            if existing:
                return existing
    generated: str = secrets.token_hex(32)
    with open(salt_file, "w", encoding="utf-8") as f:
        f.write(generated)
    return generated


def load_normalized_word_set(file_path: str) -> Set[str]:
    """Charge un fichier lexical ligne par ligne en mots normalisés."""
    words: Set[str] = set()
    if not file_path or not os.path.exists(file_path):
        return words
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            stripped: str = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            norm: str = DocumentTextUtils.normalize_word(stripped)
            if norm:
                words.add(norm)
    return words


def load_locations_with_extras(
    parser: configparser.ConfigParser, locations_file: str
) -> Set[str]:
    """Charge les communes masquées et ajoute les lieux supplémentaires INI."""
    locs: Set[str] = load_normalized_word_set(locations_file)
    extra: str = parser.get("anonymizer", "extra_locations", fallback="")
    for item in extra.split(","):
        norm: str = DocumentTextUtils.normalize_word(item.strip())
        if norm:
            locs.add(norm)
    return locs


def load_domain_aliases_map(parser: configparser.ConfigParser) -> Dict[str, str]:
    """Charge les libellés lisibles associés aux domaines professionnels."""
    aliases: Dict[str, str] = {}
    if parser.has_section("domain_aliases"):
        for k, v in parser.items("domain_aliases"):
            clean_k: str = k.strip().lower()
            clean_v: str = v.strip()
            if clean_k and clean_v:
                aliases[clean_k] = clean_v
    return aliases


def compile_custom_dates_pattern(dates_list: List[str]) -> Optional[Pattern[str]]:
    """Compile une expression régulière pour masquer les dates sensibles."""
    patterns: List[str] = []
    for raw_d in dates_list:
        m_fr = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", raw_d)
        m_iso = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", raw_d)
        if m_fr:
            dd, mm, yyyy = (
                m_fr.group(1).zfill(2),
                m_fr.group(2).zfill(2),
                m_fr.group(3),
            )
        elif m_iso:
            yyyy, mm, dd = (
                m_iso.group(1),
                m_iso.group(2).zfill(2),
                m_iso.group(3).zfill(2),
            )
        else:
            continue
        d_pat: str = str(int(dd)) if int(dd) >= 10 else f"0?{int(dd)}"
        m_pat: str = str(int(mm)) if int(mm) >= 10 else f"0?{int(mm)}"
        patterns.append(rf"{d_pat}[/\-.\s]{m_pat}[/\-.\s]{yyyy}")
        patterns.append(rf"{yyyy}[/\-.\s]{m_pat}[/\-.\s]{d_pat}")
        patterns.append(rf"{yyyy}{mm}{dd}")
        patterns.append(rf"{dd}{mm}{yyyy}")
    if not patterns:
        return None
    return re.compile(rf"(?<!\d)(?:{'|'.join(patterns)})(?!\d)")
