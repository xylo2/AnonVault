# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Adaptateur léger vers text_anonymizer.masker.SensitiveTextMasker."""
import os
import re
import sys
from typing import Any, Dict, Optional

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.masker_lexicons import MaskerLexicons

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
from text_anonymizer.masker import (  # noqa: E402
    SensitiveTextMasker as _LibSensitiveTextMasker,
)
from text_anonymizer.rules_loader import (  # noqa: E402
    ContactRulesLoader as _LibRulesLoader,
)


class SensitiveTextMasker:
    """Délègue le masquage contextuel multi-passes à la librairie TextAnonymizer."""

    SAFE_UPPER_WORDS = MaskerLexicons.SAFE_UPPER_WORDS
    EXTRA_SAFE_UPPER = MaskerLexicons.EXTRA_SAFE_UPPER
    VERBS_AND_PRONOUNS_FOLLOWING_FIRSTNAME = (
        MaskerLexicons.VERBS_AND_PRONOUNS_FOLLOWING_FIRSTNAME
    )
    CASE_SENSITIVE_LOCATIONS = MaskerLexicons.CASE_SENSITIVE_LOCATIONS
    _EN_STREET_RE = re.compile(
        r"\b\d{1,5}\s+[A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+){0,3}\s+"
        r"(?:[Ss]treet|[Ss][Tt]\.|[Rr]oad|[Rr][Dd]\.|[Aa]venue|[Aa][Vv][Ee]\.|[Ll]ane|[Dd]rive)\b"
    )
    def __init__(
        self,
        config: PipelineConfig,
        rules: ContactRulesLoader,
        manual_only: bool = False,
        vault: Optional[Any] = None,
    ) -> None:
        """Initialise l'adaptateur et le moteur TextAnonymizer sous-jacent."""
        self.config: PipelineConfig = config
        self.rules: ContactRulesLoader = rules
        self.manual_only: bool = manual_only
        self.vault: Optional[Any] = vault
        self.dynamic_tokens: Dict[str, str] = {}
        self.email_counter: int = 1
        self.phone_counter: int = 1
        self.regex_compiled: bool = False
        self._lib_cfg = _LibAnonymizerConfig(
            first_names_file="",
            locations_file="",
            surname_collisions_file="",
            excluded_words_file="",
            known_first_names=set(config.known_first_names),
            masked_locations=set(config.masked_locations),
            surname_collisions=set(config.surname_collisions),
            excluded_words=set(config.excluded_words),
            mask_ssn=config.mask_ssn,
            mask_addresses=config.mask_addresses,
            mask_urls=config.mask_urls,
            mask_financial_and_admin_ids=config.mask_financial_and_admin_ids,
            numbered_placeholders=getattr(config, "numbered_placeholders", False),
            masked_birth_dates=list(config.masked_birth_dates),
        )
        self._lib_rules = _LibRulesLoader(self._lib_cfg, manual_only=manual_only)
        self._engine = _LibSensitiveTextMasker(
            self._lib_cfg, self._lib_rules, manual_only=manual_only, vault=vault
        )

    def sync_dynamic_counters(self) -> None:
        """Synchronise les compteurs EMAIL_XXX et TEL_XXX avec le moteur externe."""
        self._engine.dynamic_tokens = self.dynamic_tokens
        self._engine.email_counter = self.email_counter
        self._engine.phone_counter = self.phone_counter
        self._engine.sync_dynamic_counters()
        self.email_counter = self._engine.email_counter
        self.phone_counter = self._engine.phone_counter
    def _sync_rules_and_config(self) -> None:
        """Transfère les règles et options actives d'AnonVault vers TextAnonymizer."""
        self._lib_cfg.known_first_names = (
            set(self.config.known_first_names) | set(self.rules.learned_first_names)
        )
        self._lib_cfg.masked_locations = set(self.config.masked_locations)
        self._lib_cfg.surname_collisions = set(self.config.surname_collisions)
        self._lib_cfg.excluded_words = set(self.config.excluded_words)
        self._lib_cfg.mask_ssn = self.config.mask_ssn
        self._lib_cfg.mask_addresses = self.config.mask_addresses
        self._lib_cfg.mask_urls = self.config.mask_urls
        self._lib_cfg.mask_financial_and_admin_ids = (
            self.config.mask_financial_and_admin_ids
        )
        self._lib_cfg.numbered_placeholders = getattr(
            self.config, "numbered_placeholders", False
        )
        self._lib_cfg.masked_birth_dates = list(self.config.masked_birth_dates)
        self._lib_rules.email_to_alias = dict(self.rules.email_to_alias)
        self._lib_rules.target_phones = dict(self.rules.target_phones)
        self._lib_rules.keyword_to_alias = dict(self.rules.keyword_to_alias)
        self._lib_rules.extra_sensitive_dates = set(self.rules.extra_sensitive_dates)
        self._lib_rules.auto_surnames = dict(self.rules.auto_surnames)
        self._lib_rules.learned_first_names = set(self.rules.learned_first_names)

    def compile_patterns(self) -> None:
        """Synchronise les règles et compile les motifs dans TextAnonymizer."""
        self._sync_rules_and_config()
        self.sync_dynamic_counters()
        self._engine.compile_patterns()
        self.regex_compiled = True

    def anonymize_text(
        self, text: str, stats_collector: Optional[Dict[str, int]] = None
    ) -> str:
        """Exécute le masquage via TextAnonymizer en conservant les compteurs."""
        if not text:
            return text
        if not self.regex_compiled:
            self.compile_patterns()
        self._engine.dynamic_tokens = self.dynamic_tokens
        self._engine.email_counter = self.email_counter
        self._engine.phone_counter = self.phone_counter
        prepared: str = text
        if not self.manual_only and self.config.mask_addresses:
            prepared = self._EN_STREET_RE.sub("[ADRESSE_MASQUEE]", prepared)
        result: str = self._engine.anonymize_text(
            prepared, stats_collector=stats_collector
        )
        self.email_counter = self._engine.email_counter
        self.phone_counter = self._engine.phone_counter
        return result
