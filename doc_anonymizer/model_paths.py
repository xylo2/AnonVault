# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Résolution des répertoires de modèles locaux hors-ligne (Whisper & spaCy)."""
import os

_ROOT_DIR: str = os.path.realpath(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def get_whisper_local_model_dir(model_size: str = "base") -> str:
    """Retourne le dossier local du modèle Whisper s'il est présent hors-ligne."""
    clean_size: str = (model_size or "base").strip()
    candidates = (
        os.path.join(_ROOT_DIR, ".whisper_cache", clean_size),
        os.path.join(_ROOT_DIR, ".whisper_cache", f"faster-whisper-{clean_size}"),
        os.path.join(_ROOT_DIR, "models", "whisper", clean_size),
    )
    for cand in candidates:
        resolved: str = os.path.realpath(cand)
        if os.path.isdir(resolved):
            return resolved
    return ""


def get_spacy_local_model_dir(model_name: str = "fr_core_news_lg") -> str:
    """Retourne le dossier local du modèle spaCy s'il est présent hors-ligne."""
    clean_name: str = (model_name or "fr_core_news_lg").strip()
    candidates = (
        os.path.join(_ROOT_DIR, ".spacy_cache", clean_name),
        os.path.join(_ROOT_DIR, "models", "spacy", clean_name),
    )
    for cand in candidates:
        resolved: str = os.path.realpath(cand)
        if os.path.isdir(resolved):
            return resolved
    return ""
