# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Adaptateur léger vers text_anonymizer.rules_loader.ContactRulesLoader."""

import os
import re
import sys
from typing import Dict, List, Set
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.text_utils import DocumentTextUtils

_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _cand in (
    os.path.join(os.path.dirname(_ROOT), "TextAnonymizer"),
    os.path.join(os.path.dirname(_ROOT), "TextAnonymizer", "src"),
):
    if os.path.isdir(_cand):
        if _cand in sys.path:
            sys.path.remove(_cand)
        sys.path.insert(0, _cand)

from text_anonymizer.config import AnonymizerConfig as _LibAnonymizerConfig  # noqa: E402
from text_anonymizer.rules_loader import ContactRulesLoader as _LibRulesLoader  # noqa: E402


class ContactRulesLoader:
    """Délègue l'indexation des règles de contacts et noms à TextAnonymizer."""

    def __init__(self, config: PipelineConfig, manual_only: bool = False) -> None:
        """Initialise l'adaptateur avec la configuration du pipeline."""
        self.config: PipelineConfig = config
        self.manual_only: bool = manual_only
        self.lib_config = _LibAnonymizerConfig(
            first_names_file=config.first_names_file,
            locations_file=config.locations_file,
            surname_collisions_file=config.surname_collisions_file,
            excluded_words_file=config.excluded_words_file,
        )
        self.lib_rules = _LibRulesLoader(self.lib_config, manual_only=manual_only)
        self.last_name_to_aliases: Dict[str, Set[str]] = {}
        self.last_name_display: Dict[str, str] = {}
        self.alias_words: Set[str] = {
            "contact",
            "mail",
            "tel",
            "sms",
            "chat",
            "pseudo",
            "email",
        }

    def _sync_config(self) -> None:
        """Synchronise les listes et options actives de PipelineConfig."""
        for attr in (
            "first_names_file",
            "locations_file",
            "surname_collisions_file",
            "excluded_words_file",
        ):
            setattr(self.lib_config, attr, getattr(self.config, attr))
        for attr in (
            "known_first_names",
            "masked_locations",
            "surname_collisions",
            "excluded_words",
        ):
            setattr(self.lib_config, attr, set(getattr(self.config, attr)))
        for attr in (
            "mask_ssn",
            "mask_addresses",
            "mask_urls",
            "mask_financial_and_admin_ids",
        ):
            setattr(self.lib_config, attr, getattr(self.config, attr))
        self.lib_config.numbered_placeholders = getattr(
            self.config, "numbered_placeholders", False
        )
        self.lib_config.masked_birth_dates = list(self.config.masked_birth_dates)

    def is_first_name(self, token: str) -> bool:
        """Vérifie si un jeton est un prénom connu ou appris."""
        norm: str = DocumentTextUtils.normalize_word(token)
        known = self.lib_config.known_first_names | self.lib_rules.learned_first_names
        parts: List[str] = [p for p in norm.split("-") if p]
        return bool(norm) and (
            norm in known or (len(parts) > 1 and all(p in known for p in parts))
        )

    @staticmethod
    def is_one_edit_away(word_a: str, word_b: str) -> bool:
        """Vérifie si deux mots normalisés sont à au plus une édition d'écart."""
        a, b = (
            DocumentTextUtils.normalize_word(word_a),
            DocumentTextUtils.normalize_word(word_b),
        )
        if not a or not b or abs(len(a) - len(b)) > 1:
            return False
        if len(a) == len(b):
            return sum(1 for ca, cb in zip(a, b) if ca != cb) <= 1
        shorter, longer = (a, b) if len(a) < len(b) else (b, a)
        i = j = diffs = 0
        while i < len(shorter) and j < len(longer):
            if shorter[i] != longer[j]:
                diffs += 1
                if diffs > 1:
                    return False
                j += 1
            else:
                i += 1
                j += 1
        return True

    def load_all(self) -> bool:
        """
        Charge les règles de contacts dans TextAnonymizer selon la priorité métier.
        """
        self._sync_config()
        self.lib_config.contacts_file = (
            "" if self.manual_only else self.config.contacts_file
        )
        self.lib_config.manual_contacts_file = self.config.manual_contacts_file
        self.lib_config.discovered_contacts_file = (
            "" if self.manual_only else self.config.discovered_contacts_file
        )
        self.lib_config.discovered_chats_file = (
            "" if self.manual_only else self.config.discovered_chats_file
        )
        self.lib_rules.load_all()
        self.lib_config.known_first_names.update(self.config.known_first_names)
        self.last_name_to_aliases.clear()
        self.last_name_display.clear()
        self.alias_words = {"contact", "mail", "tel", "sms", "chat", "pseudo", "email"}
        for alias in (
            list(self.lib_rules.keyword_to_alias.values())
            + list(self.lib_rules.email_to_alias.values())
            + list(self.lib_rules.target_phones.values())
        ):
            self.alias_words.update(
                w
                for t in re.split(r"[^A-Za-zÀ-ÿ0-9]+", alias or "")
                if len(w := DocumentTextUtils.normalize_word(t)) >= 2
            )
        if (
            not self.manual_only
            and self.config.contacts_file
            and os.path.isfile(self.config.contacts_file)
        ):
            with open(
                self.config.contacts_file, "r", encoding="utf-8", errors="ignore"
            ) as f_in:
                for ln in (
                    raw.strip()
                    for raw in f_in
                    if "=" in raw and not raw.lstrip().startswith("#")
                ):
                    target, alias, _ = DocumentTextUtils.resolve_contact_pair(
                        *ln.split("=", 1)
                    )
                    words = [w for w in re.split(r"[\s\-]+", target) if w]
                    if (
                        len(words) >= 2
                        and "@" not in target
                        and len(w1 := DocumentTextUtils.normalize_word(words[-1])) >= 4
                        and not self.is_first_name(w1)
                    ):
                        self.last_name_display.setdefault(w1, words[-1].capitalize())
                        self.last_name_to_aliases.setdefault(w1, set()).add(alias)
        for sur in self.lib_rules.auto_surnames:
            self.last_name_display.setdefault(sur, sur.capitalize())
            self.last_name_to_aliases.setdefault(sur, {f"{sur[:1].upper()}."})
        return True

    def __getattr__(self, name: str):
        """Délègue les attributs internes (full_targets, etc.) à lib_rules."""
        return getattr(self.lib_rules, name)
