# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Transcription vocale multi-interlocuteurs via AudioTranscriber."""

from __future__ import annotations
import os
import threading
from typing import TYPE_CHECKING, Any, Callable, Optional, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.text_utils import DocumentTextUtils

if TYPE_CHECKING:
    from audio_transcriber import AudioTranscriber

ProgressCallback = Callable[[int, int], None]


def _import_audio_transcriber_classes() -> Tuple[Any, Any]:
    """Importe AudioTranscriber depuis le venv ou le dépôt voisin AudioTranscriber."""
    from audio_transcriber import AudioTranscriber, TranscriberConfig

    return AudioTranscriber, TranscriberConfig


class CommunicationExtractor:
    """Gère la transcription vocale audio, vidéo et Audacity (.aup3)."""

    MAIN_CHARACTER_TOKEN: str = "{MAIN_CHARACTER}"

    def __init__(
        self,
        config: PipelineConfig,
        doc_extractor: Optional[Any] = None,
        stop_event: Optional[threading.Event] = None,
    ) -> None:
        """
        Initialise l'extracteur média avec chargement paresseux d'AudioTranscriber.
        """
        self.config: PipelineConfig = config
        self.doc_extractor: Optional[Any] = doc_extractor
        self.stop_event: threading.Event = stop_event or threading.Event()
        self._audio_engine: Optional[AudioTranscriber] = None
        self._whisper_model: Optional[Any] = None
        self._whisper_cache_dir: str = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", ".whisper_cache"
        )

    @property
    def audio_engine(self) -> Optional[AudioTranscriber]:
        """Charge paresseusement le moteur audio_transcriber avec cache local."""
        if not self.config.enable_audio:
            return None
        if self._audio_engine is None:
            AudioTranscriberCls, TranscriberConfigCls = (
                _import_audio_transcriber_classes()
            )
            cache_dir: str = os.path.normpath(self._whisper_cache_dir)
            os.makedirs(cache_dir, exist_ok=True)
            cfg = TranscriberConfigCls(
                model_size=self.config.whisper_model,
                device="cpu",
                compute_type="int8",
                beam_size=5,
                vad_filter=True,
                enable_diarization=getattr(self.config, "enable_diarization", True),
                cache_dir=cache_dir,
            )
            self._audio_engine = AudioTranscriberCls(
                config=cfg, model_override=self._whisper_model
            )
        elif self._whisper_model is not None and self._audio_engine._model is None:
            self._audio_engine._model = self._whisper_model
        return self._audio_engine

    @property
    def whisper_model(self) -> Optional[Any]:
        """Expose le modèle sous-jacent d'audio_transcriber."""
        engine = self.audio_engine
        return engine.model if engine is not None else None

    def extract_audio(
        self,
        file_path: str,
        media_label: str = "AUDIO",
        on_progress: Optional[ProgressCallback] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        """Transcrit un fichier audio, vidéo ou projet .aup3."""
        if self.stop_event.is_set():
            return None, "Interrompu par l'utilisateur"
        engine: Optional[AudioTranscriber] = self.audio_engine
        if not self.config.enable_audio or engine is None:
            return None, "Transcription audio/vidéo désactivée"
        file_name: str = os.path.basename(file_path)
        phone_match = DocumentTextUtils.REGEX_PHONE.search(file_name)
        part_line: str = (
            f"PARTICIPANTS : {self.MAIN_CHARACTER_TOKEN} et {phone_match.group(0)}\n"
            if phone_match
            else ""
        )
        try:
            try:
                result = engine.transcribe(
                    file_path, stop_event=self.stop_event, on_progress=on_progress
                )
            except TypeError:
                result = engine.transcribe(file_path, stop_event=self.stop_event)
            if self.stop_event.is_set():
                return None, "Interrompu par l'utilisateur"
            diarized_on: bool = bool(getattr(self.config, "enable_diarization", True))
            include_spk: bool = diarized_on and len(result.speakers) >= 2
            body_txt: str = result.to_timestamped_text(
                include_speaker=include_spk
            ).strip()
            if not body_txt:
                return None, "Aucune parole détectée dans le média"
            return (
                (
                    f"{'=' * 40}\n{media_label} :"
                    f" {file_name}\n{part_line}{'-' * 40}\n{body_txt}\n\n"
                ),  # fmt: skip
                None,
            )
        except Exception as exc:
            err_low: str = str(exc).lower()
            if (
                "no audio" in err_low
                or "audio stream" in err_low
                or "invalid data" in err_low
            ):
                return None, "Vidéo sans piste audio exploitable"
            return None, f"Erreur transcription média ({exc})"

    def extract_video(self, file_path: str) -> Tuple[Optional[str], Optional[str]]:
        """Transcrit la piste vocale d'une vidéo."""
        return self.extract_audio(file_path, media_label="VIDÉO")

    def extract_audacity_aup3(
        self, file_path: str
    ) -> Tuple[Optional[str], Optional[str]]:
        """Transcrit un projet Audacity .aup3."""
        return self.extract_audio(file_path, media_label="AUDIO")
