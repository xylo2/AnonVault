# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont d'importation local vers la librairie DocumentExtractor."""

import os
import sys
import threading
from typing import Optional

_ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SIBLING_SRC: str = os.path.realpath(
    os.path.join(_ROOT_DIR, "..", "DocumentExtractor", "src")
)
if os.path.isdir(_SIBLING_SRC):
    if _SIBLING_SRC in sys.path:
        sys.path.remove(_SIBLING_SRC)
    sys.path.insert(0, _SIBLING_SRC)
    if "document_extractor" in sys.modules:
        del sys.modules["document_extractor"]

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
