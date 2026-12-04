# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Pont vers AudioTranscriber pour la transcription hors-ligne (import paresseux)."""
import logging
import os
from typing import Any, Callable, Dict, Optional, Tuple
from doc_anonymizer.model_paths import get_whisper_local_model_dir

logger = logging.getLogger("doc_anonymizer.audio_bridge")
_TRANSCRIBER_CACHE: Dict[str, Any] = {}


def transcribe_audio_file(
    file_path: str,
    model_size: str = "small",
    language: str = "fr",
    progress_callback: Optional[Callable[[str], None]] = None,
) -> Tuple[str, Optional[str]]:
    """Transcrit un fichier audio local en texte via faster-whisper hors-ligne."""
    if not file_path or not os.path.isfile(file_path):
        return "", f"Fichier audio introuvable : {file_path}"
    local_model_dir: str = get_whisper_local_model_dir(model_size)
    target: str = local_model_dir if local_model_dir else model_size
    try:
        from audio_transcriber import AudioTranscriber  # type: ignore[import-untyped]

        if target not in _TRANSCRIBER_CACHE:
            if progress_callback is not None:
                progress_callback(f"Chargement du modèle audio ({model_size})...")
            _TRANSCRIBER_CACHE[target] = AudioTranscriber(
                model_size=target,
                language=language,
            )
        transcriber = _TRANSCRIBER_CACHE[target]
        text: str = transcriber.transcribe(file_path)
        return str(text or ""), None
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.warning("Échec transcription audio '%s' : %s", file_path, exc)
        return "", str(exc)
