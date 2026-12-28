# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant le sélecteur de gabarit de lot IA à l'Étape 6."""

import tkinter as tk
from typing import Any, Dict
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class GuiBatchPresetMixin:
    """Synchronise le gabarit de volume de lot IA à l'Étape 6."""

    BATCH_PRESET_TOKENS: Dict[str, int] = {
        "Lot léger (~25 000 tokens — idéal IA gratuites)": 25000,
        "Lot standard (~60 000 tokens — recommandé)": 60000,
        "Grand contexte (~150 000 tokens — Gemini Pro / Claude)": 150000,
    }

    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _on_batch_preset_selected(self, _value: str = "") -> None:
        """Enregistre le gabarit de tokens choisi à l'Étape 6 dans config.ini."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not hasattr(self, "batch_preset_var"):
            return
        preset_var = self.batch_preset_var  # type: ignore[attr-defined]
        tokens: int = int(self.BATCH_PRESET_TOKENS.get(preset_var.get(), 60000))
        data = WorkspaceSettingsManager.load_settings(ini_path)
        data["max_batch_tokens"] = tokens
        WorkspaceSettingsManager.save_settings(ini_path, data)
        formatted: str = f"{tokens:,}".replace(",", " ")
        self.status_var.set(f"Gabarit de lot IA réglé sur ~{formatted} tokens.")

    def _sync_batch_preset_from_ini(self, ini_path: str) -> None:
        """Aligne le sélecteur de gabarit de l'Étape 6 sur config.ini."""
        if not hasattr(self, "batch_preset_var"):
            return
        data = WorkspaceSettingsManager.load_settings(ini_path)
        cur_tokens: int = int(data.get("max_batch_tokens", 60000))
        best_label: str = min(
            self.BATCH_PRESET_TOKENS.keys(),
            key=lambda k: abs(int(self.BATCH_PRESET_TOKENS[k]) - cur_tokens),
        )
        preset_var = self.batch_preset_var  # type: ignore[attr-defined]
        preset_var.set(best_label)
