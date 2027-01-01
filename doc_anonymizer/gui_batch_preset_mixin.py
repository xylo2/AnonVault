# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant les sélecteurs de volume et de fichiers max par lot à l'Étape 6."""

import tkinter as tk
from typing import Dict
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class GuiBatchPresetMixin:
    """Synchronise le gabarit de tokens et le plafond de fichiers de l'Étape 6."""

    BATCH_PRESET_TOKENS: Dict[str, int] = {
        "Lot léger (~25 000 tokens — idéal IA gratuites)": 25000,
        "Lot standard (~60 000 tokens — recommandé)": 60000,
        "Grand contexte (~150 000 tokens — Gemini Pro / Claude)": 150000,
    }

    FILES_PER_FOLDER_OPTIONS: Dict[str, int] = {
        "1": 1,
        "5": 5,
        "10": 10,
        "20": 20,
        "50": 50,
        "Illimité": 0,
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

    def _on_files_per_folder_selected(self, _value: str = "") -> None:
        """Enregistre le plafond de fichiers par dossier dans config.ini."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not hasattr(self, "files_per_folder_var"):
            return
        lbl: str = self.files_per_folder_var.get()  # type: ignore[attr-defined]
        limit: int = int(self.FILES_PER_FOLDER_OPTIONS.get(lbl, 10))
        data = WorkspaceSettingsManager.load_settings(ini_path)
        data["files_per_folder"] = limit
        WorkspaceSettingsManager.save_settings(ini_path, data)
        txt: str = "illimité" if limit <= 0 else f"{limit} fichier(s) max/dossier"
        self.status_var.set(f"Découpage des lots réglé sur {txt}.")

    def _sync_batch_preset_from_ini(self, ini_path: str) -> None:
        """Aligne les sélecteurs de volume et de fichiers max sur config.ini."""
        data = WorkspaceSettingsManager.load_settings(ini_path)
        if hasattr(self, "batch_preset_var"):
            cur_tokens: int = int(data.get("max_batch_tokens", 60000))
            best_label: str = min(
                self.BATCH_PRESET_TOKENS.keys(),
                key=lambda k: abs(int(self.BATCH_PRESET_TOKENS[k]) - cur_tokens),
            )
            self.batch_preset_var.set(best_label)  # type: ignore[attr-defined]
        if hasattr(self, "files_per_folder_var"):
            cur_files: int = int(data.get("files_per_folder", 10))
            lbl_files: str = "Illimité" if cur_files <= 0 else str(cur_files)
            if lbl_files not in self.FILES_PER_FOLDER_OPTIONS:
                lbl_files = "10"
            self.files_per_folder_var.set(lbl_files)  # type: ignore[attr-defined]
