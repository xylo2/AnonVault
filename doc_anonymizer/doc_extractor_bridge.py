# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont d'importation local vers la librairie DocumentExtractor."""

import threading
from typing import Optional
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DocumentExtractor", purge_cached_module=True)

from document_extractor import (  # noqa: E402
    DocumentExtractor,
    ExtractedDocument,
    ExtractionBatchResult,
    ExtractorConfig,
)


def create_document_extractor(
    enable_ocr: bool = True,
    main_character_token: str = "Utilisateur_A",
    stop_event: Optional[threading.Event] = None,
) -> DocumentExtractor:
    """Construit une instance configurée de DocumentExtractor."""
    cfg = ExtractorConfig(
        enable_ocr=enable_ocr,
        enable_audio=False,
        main_character_token=main_character_token,
    )
    return DocumentExtractor(config=cfg, stop_event=stop_event)


__all__ = [
    "DocumentExtractor",
    "ExtractedDocument",
    "ExtractionBatchResult",
    "ExtractorConfig",
    "create_document_extractor",
]
