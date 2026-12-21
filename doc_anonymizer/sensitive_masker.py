# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Adaptateur mince vers text_anonymizer.SensitiveTextMasker pour AnonVault."""

import inspect
import re
from typing import Any, Dict, List, Optional, Tuple

from text_anonymizer import ContactRulesLoader, SensitiveTextMasker as _CoreMasker

from doc_anonymizer.config_manager import PipelineConfig


class _MaskerMeta(type):
    """Délègue automatiquement les attributs de classe à _CoreMasker."""

    def __getattr__(cls, name: str) -> Any:
        """Retourne l'attribut de classe correspondant sur _CoreMasker."""
        return getattr(_CoreMasker, name)


class SensitiveTextMasker(metaclass=_MaskerMeta):
    """Façade compatible avec AnonVault délégant le masquage à text_anonymizer."""

    def __init__(
        self,
        config: PipelineConfig,
        rules: ContactRulesLoader,
        manual_only: bool = False,
        vault: Optional[Any] = None,
        **kwargs: Any,
    ) -> None:
        """Initialise le moteur de masquage partagé avec les règles chargées."""
        self.config, self.rules, self.manual_only = config, rules, manual_only
        core_cfg, core_rules, core_vault = (
            getattr(config, "_core", config),
            getattr(rules, "_core", rules),
            getattr(vault, "_core", vault),
        )
        try:
            self._engine: _CoreMasker = _CoreMasker(
                core_cfg,
                core_rules,
                manual_only=manual_only,
                vault=core_vault,
                **kwargs,
            )
        except TypeError:
            self._engine = _CoreMasker(core_cfg, core_rules, manual_only=manual_only)
            if core_vault is not None:
                self._engine.vault = core_vault
        self._accepts_stats: bool = (
            "stats" in inspect.signature(self._engine.anonymize_text).parameters
        )

    def __getattr__(self, name: str) -> Any:
        """Délègue tout attribut ou méthode non redéfini au moteur _CoreMasker."""
        return getattr(self._engine, name)

    @property
    def dynamic_tokens(self) -> Dict[str, str]:
        """Expose le cache des jetons dynamiques attribués."""
        return self._engine.dynamic_tokens

    @dynamic_tokens.setter
    def dynamic_tokens(self, value: Dict[str, str]) -> None:
        """Met à jour le cache des jetons dynamiques et resynchronise les compteurs."""
        self._engine.dynamic_tokens = value
        self.sync_dynamic_counters()

    def sync_dynamic_counters(self) -> None:
        """Recalibre les compteurs dynamiques selon les jetons déjà alloués."""
        counters: Dict[str, int] = getattr(self._engine, "dynamic_counters", {})
        for tok in getattr(self._engine, "dynamic_tokens", {}).values():
            match = re.fullmatch(r"([A-Z_]+)_(\d+)", str(tok))
            if match:
                prefix, num_val = match.group(1), int(match.group(2))
                counters[prefix] = max(int(counters.get(prefix, 0)), num_val)
                if prefix == "EMAIL" and hasattr(self._engine, "email_counter"):
                    self._engine.email_counter = max(
                        int(self._engine.email_counter), num_val + 1
                    )
                elif prefix == "TEL" and hasattr(self._engine, "phone_counter"):
                    self._engine.phone_counter = max(
                        int(self._engine.phone_counter), num_val + 1
                    )

    def get_dynamic_mapping_entries(self) -> List[Tuple[str, str]]:
        """Retourne les correspondances dynamiques (valeur_brute, jeton) triées."""
        return self._engine.get_dynamic_mapping_entries()

    def anonymize_text(
        self,
        text: str,
        stats: Optional[Dict[str, int]] = None,
        stats_collector: Optional[Dict[str, int]] = None,
    ) -> str:
        """Applique les règles explicites puis les détections contextuelles."""
        target_stats = stats if stats is not None else stats_collector
        res: str = (
            self._engine.anonymize_text(text, stats=target_stats)
            if self._accepts_stats
            else self._engine.anonymize_text(text)
        )
        return re.sub(r"\b([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ])\.\.(?!\.)", r"\1.", res)
