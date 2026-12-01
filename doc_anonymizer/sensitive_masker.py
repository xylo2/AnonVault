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

from text_anonymizer.masker import (  # noqa: E402
    SensitiveTextMasker as _LibSensitiveTextMasker,
)


class SensitiveTextMasker:
    """Délègue le masquage contextuel multi-passes à TextAnonymizer."""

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
        """Initialise l'adaptateur autour de lib_config et lib_rules partagés."""
        self.config: PipelineConfig = config
        self.rules: ContactRulesLoader = rules
        self.manual_only: bool = manual_only
        self.vault: Optional[Any] = vault
        self.dynamic_tokens: Dict[str, str] = {}
        self.email_counter: int = 1
        self.phone_counter: int = 1
        self.regex_compiled: bool = False
        self._engine = _LibSensitiveTextMasker(
            rules.lib_config, rules.lib_rules, manual_only=manual_only, vault=vault
        )

    def sync_dynamic_counters(self) -> None:
        """Synchronise les compteurs EMAIL_XXX et TEL_XXX avec le moteur externe."""
        self._engine.dynamic_tokens = self.dynamic_tokens
        self._engine.email_counter = self.email_counter
        self._engine.phone_counter = self.phone_counter
        self._engine.sync_dynamic_counters()
        self.email_counter = self._engine.email_counter
        self.phone_counter = self._engine.phone_counter

    def compile_patterns(self) -> None:
        """Synchronise la configuration et compile les motifs dans TextAnonymizer."""
        self.rules._sync_config()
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
        prepared: str = (
            self._EN_STREET_RE.sub("[ADRESSE_MASQUEE]", text)
            if (not self.manual_only and self.config.mask_addresses)
            else text
        )
        result: str = self._engine.anonymize_text(
            prepared, stats_collector=stats_collector
        )
        self.email_counter = self._engine.email_counter
        self.phone_counter = self._engine.phone_counter
        return result
