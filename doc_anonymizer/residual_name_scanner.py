# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Détection des noms résiduels, validation lexicale et rapprochement phonétique."""
from difflib import SequenceMatcher
import re
from typing import Dict, List, Optional, Pattern, Tuple
from doc_anonymizer.audit_lexicons import AuditLexicons
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.text_utils import DocumentTextUtils


class ResidualNameScanner:
    """Analyse les textes anonymisés pour repérer les noms propres résiduels."""

    PAIR_PATTERN: Pattern[str] = re.compile(
        r"\b([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]"
        r"[A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇéèêëàâäîïôöùûüç-]{1,25})[ \t]+"
        r"(?:(?:de|du|des|d'|le|la|van|von|ben|el|al|dos|da|di)[ \t]+)?"
        r"([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]"
        r"[A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇéèêëàâäîïôöùûüç-]{1,25})\b"
    )

    TITLE_PATTERN: Pattern[str] = re.compile(
        r"\b(?:Dr|Docteur|Pr|Professeur|Mme|Madame|M\.|Monsieur|"
        r"Mlle|Mademoiselle|Me|Maître|Maitre|Famille)\.?\s+"
        r"(?:(?:de|du|des|d'|le|la|van|von|ben|el|al|dos|da|di)\s+)?"
        r"([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]"
        r"[A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇéèêëàâäîïôöùûüç-]{1,25})\b"
    )

    MASKED_PREFIXES: Tuple[str, ...] = (
        "TEL_", "EMAIL_", "AUTRE_", "CONTACT_MAIL_",
        "LIEU_MASQUE", "URL_MASQUEE", "ADRESSE_MASQUEE",
        "NUM_SECU", "IBAN_", "BIC_", "ID_FRANCE", "NUM_ALLOCATAIRE",
        "NUM_FISCAL", "PERSONNAGE_",
    )

    COMPOUND_PLACE_PARTICLES = AuditLexicons.COMPOUND_PLACE_PARTICLES
    COMMON_FRENCH_STOPWORDS = AuditLexicons.COMMON_FRENCH_STOPWORDS
    AMBIGUOUS_FIRST_NAMES = AuditLexicons.AMBIGUOUS_FIRST_NAMES

    def __init__(
        self, config: PipelineConfig, rules: ContactRulesLoader
    ) -> None:
        """Initialise l'analyseur avec la configuration et les règles actives."""
        self.config: PipelineConfig = config
        self.rules: ContactRulesLoader = rules
    @staticmethod
    def phonetic_french_key(word: str) -> str:
        """Calcule une clé phonétique française simplifiée pour rapprocher les variantes."""
        s: str = DocumentTextUtils.normalize_word(word)
        s = re.sub(r"[^a-z]", "", s)
        if not s:
            return ""
        s = s.replace("ph", "f").replace("qu", "k").replace("q", "k")
        s = s.replace("c", "k").replace("g", "k")
        s = s.replace("p", "b").replace("t", "d")
        s = s.replace("v", "f").replace("z", "s")
        s = re.sub(r"[aeiouy]+", "a", s)
        s = re.sub(r"(.)\1+", r"\1", s)
        if len(s) > 3 and s[-1] in {"d", "s", "x"}:
            s = s[:-1]
        return s

    @staticmethod
    def format_first_name_case(token: str) -> str:
        """Capitalise proprement un prénom simple ou composé."""
        parts: List[str] = re.split(r"(-)", token.strip())
        return "".join(p.capitalize() if p != "-" else p for p in parts)

    def suggest_alias_from_fuzzy_last_name(
        self, display_name: str
    ) -> Optional[Tuple[str, str]]:
        """Suggère un alias si le nom candidat est proche d'un nom connu."""
        if not self.rules.last_name_to_aliases:
            return None
        tokens: List[str] = display_name.strip().split()
        candidate_last: str = tokens[-1] if tokens else display_name.strip()
        if self.rules.is_first_name(candidate_last):
            return None
        norm_cand: str = DocumentTextUtils.normalize_word(candidate_last)
        if len(norm_cand) < 5 or norm_cand in self.COMMON_FRENCH_STOPWORDS:
            return None
        cand_phon: str = self.phonetic_french_key(norm_cand)
        best_score: float = 0.0
        best_known: str = ""
        for known_last in self.rules.last_name_to_aliases.keys():
            if len(known_last) < 5 or known_last == norm_cand:
                continue
            if abs(len(known_last) - len(norm_cand)) > 2:
                continue
            ratio: float = SequenceMatcher(None, norm_cand, known_last).ratio()
            known_phon: str = self.phonetic_french_key(known_last)
            if cand_phon and cand_phon == known_phon and ratio >= 0.65:
                ratio = min(1.0, ratio + 0.15)
            if ratio > best_score:
                best_score = ratio
                best_known = known_last
        if best_score >= 0.78 and best_known:
            disp_known: str = self.rules.last_name_display.get(
                best_known, best_known.capitalize()
            )
            if len(tokens) >= 2:
                first_disp: str = self.format_first_name_case(next(iter(tokens)))
                return f"{first_disp} {disp_known[:1].upper()}.", disp_known
            return f"{disp_known[:1].upper()}.", disp_known
        return None
    def is_truncated_place_fragment(self, cleaned: str) -> bool:
        """Détecte un fragment de toponyme composé tronqué (ex: 'Saint-Martin-De')."""
        if "-" not in cleaned:
            return False
        hyphen_parts: List[str] = [
            DocumentTextUtils.normalize_word(p)
            for p in cleaned.split("-")
            if p.strip()
        ]
        if not hyphen_parts or hyphen_parts[-1] in self.COMPOUND_PLACE_PARTICLES:
            return True
        return next(iter(hyphen_parts)) in {"saint", "sainte", "st", "ste"}

    def is_valid_word(self, word: str) -> bool:
        """Vérifie qu'un mot candidat est un nom propre plausible et non un mot-outil."""
        cleaned: str = word.strip().strip("-")
        if len(cleaned) < 2 or cleaned.upper().startswith(self.MASKED_PREFIXES):
            return False
        if any(ch.isdigit() for ch in cleaned) or self.is_truncated_place_fragment(cleaned):
            return False
        norm: str = DocumentTextUtils.normalize_word(cleaned)
        return (
            len(norm) >= 2
            and norm not in self.COMMON_FRENCH_STOPWORDS
            and norm not in self.config.excluded_words
            and norm not in self.rules.alias_words
            and norm not in self.config.masked_locations
        )

    def is_plausible_pair(self, p1: str, p2: str) -> bool:
        """Valide une paire (p1, p2) en écartant les faux positifs et sigles."""
        if not (self.is_valid_word(p1) and self.is_valid_word(p2)):
            return False
        if p1.isupper() and p2.isupper() and len(p1) <= 4 and len(p2) <= 4:
            return False
        f1: bool = self.rules.is_first_name(p1)
        f2: bool = self.rules.is_first_name(p2)
        if not (f1 or f2) or (f1 and f2):
            return False
        first_tok, last_tok = (p1, p2) if f1 else (p2, p1)
        norm_first: str = DocumentTextUtils.normalize_word(first_tok)
        norm_last: str = DocumentTextUtils.normalize_word(last_tok)
        if len(norm_last) < 3:
            return False
        if norm_first in self.AMBIGUOUS_FIRST_NAMES:
            if norm_last not in self.rules.last_name_to_aliases and not last_tok.isupper():
                return False
        nk: str = DocumentTextUtils.normalize_word(f"{p1} {p2}")
        ni: str = DocumentTextUtils.normalize_word(f"{p2} {p1}")
        return nk not in self.rules.full_targets and ni not in self.rules.full_targets

    def is_entry_still_valid(self, display_name: str) -> bool:
        """Vérifie si une entrée déjà présente dans l'état JSON reste valide."""
        tokens: List[str] = display_name.strip().split()
        if len(tokens) == 2:
            return self.is_plausible_pair(tokens[0], tokens[1])
        if len(tokens) == 1:
            tok: str = next(iter(tokens))
            norm: str = DocumentTextUtils.normalize_word(tok)
            return (
                self.is_valid_word(tok)
                and not self.rules.is_first_name(tok)
                and len(norm) >= 3
                and norm not in self.rules.full_targets
            )
        return False

    def extract_candidates_from_text(self, text: str) -> List[str]:
        """Extrait tous les noms ou paires candidats plausibles depuis un texte."""
        found: List[str] = []
        for m in self.PAIR_PATTERN.finditer(text):
            p1, p2 = m.group(1), m.group(2)
            if self.is_plausible_pair(p1, p2):
                found.append(f"{p1} {p2}")
        for m in self.TITLE_PATTERN.finditer(text):
            name: str = m.group(1)
            norm_name: str = DocumentTextUtils.normalize_word(name)
            if (
                self.is_valid_word(name)
                and not self.rules.is_first_name(name)
                and len(norm_name) >= 3
                and norm_name not in self.rules.full_targets
            ):
                found.append(name)
        return found
