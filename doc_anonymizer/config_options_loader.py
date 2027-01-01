# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement des options INI d'anonymisation et d'extraction."""

import configparser
from typing import Any
from doc_anonymizer.date_range_filter import DateRangeFilter


def _load_batch_thresholds(cfg: Any, parser: configparser.ConfigParser) -> None:
    """Calcule les plafonds de tokens et de fichiers par lot."""
    has_bytes: bool = parser.has_option("anonymization", "max_batch_bytes")
    raw_tokens: int = parser.getint("anonymization", "max_batch_tokens", fallback=0)
    if raw_tokens > 0:
        cfg.max_batch_tokens = max(4000, raw_tokens)
        cfg.max_batch_bytes = (
            parser.getint(
                "anonymization", "max_batch_bytes", fallback=cfg.max_batch_tokens * 4
            )
            if has_bytes
            else cfg.max_batch_tokens * 4
        )
    else:
        cfg.max_batch_bytes = parser.getint(
            "anonymization", "max_batch_bytes", fallback=184320
        )
        cfg.max_batch_tokens = max(4000, cfg.max_batch_bytes // 4)
    cfg.max_batch_files = parser.getint("anonymization", "max_batch_files", fallback=50)
    cfg.files_per_folder = max(
        0, parser.getint("anonymization", "files_per_folder", fallback=10)
    )
    cfg.min_audit_occurrences = max(
        1, parser.getint("anonymization", "min_audit_occurrences", fallback=1)
    )


def load_anonymization_options(cfg: Any, parser: configparser.ConfigParser) -> None:
    """Remplit les attributs d'anonymisation de PipelineConfig."""
    cfg.main_character_name = parser.get(
        "anonymization", "main_character_name", fallback="Personnage_Principal"
    ).strip()
    cfg.file_prefix = parser.get(
        "anonymization", "file_prefix", fallback="anonymized_"
    ).strip()
    _load_batch_thresholds(cfg, parser)
    cfg.mask_ssn = parser.getboolean("anonymization", "mask_ssn", fallback=True)
    cfg.mask_addresses = parser.getboolean(
        "anonymization", "mask_addresses", fallback=True
    )
    cfg.mask_urls = parser.getboolean("anonymization", "mask_urls", fallback=True)
    cfg.mask_financial_and_admin_ids = parser.getboolean(
        "anonymization", "mask_financial_and_admin_ids", fallback=True
    )
    cfg.numbered_placeholders = parser.getboolean(
        "anonymization", "numbered_placeholders", fallback=False
    )
    cfg.visual_pdf_redaction = parser.getboolean(
        "anonymization", "visual_pdf_redaction", fallback=False
    )
    cfg.clean_metadata_before_export = parser.getboolean(
        "anonymization", "clean_metadata_before_export", fallback=True
    )
    raw_dates: str = parser.get("anonymization", "masked_birth_dates", fallback="")
    cfg.masked_birth_dates = [d.strip() for d in raw_dates.split(",") if d.strip()]
    cfg.custom_birth_date_pattern = cfg._compile_custom_dates_pattern(
        cfg.masked_birth_dates
    )


def load_extraction_options(cfg: Any, parser: configparser.ConfigParser) -> None:
    """Remplit les attributs d'extraction de PipelineConfig."""
    cfg.enable_ocr = parser.getboolean("extraction", "enable_ocr", fallback=True)
    cfg.enable_audio = parser.getboolean("extraction", "enable_audio", fallback=True)
    cfg.enable_diarization = parser.getboolean(
        "extraction", "enable_diarization", fallback=True
    )
    cfg.ignore_google_chat_images = parser.getboolean(
        "extraction", "ignore_google_chat_images", fallback=True
    )
    cfg.whisper_model = parser.get(
        "extraction", "whisper_model", fallback="base"
    ).strip()
    cfg.defer_heavy_files = parser.getboolean(
        "extraction", "defer_heavy_files", fallback=True
    )
    cfg.heavy_file_threshold_mb = parser.getfloat(
        "extraction", "heavy_file_threshold_mb", fallback=25.0
    )
    cfg.extraction_workers = parser.getint(
        "extraction", "extraction_workers", fallback=0
    )
    cfg.date_from = parser.get("extraction", "date_from", fallback="").strip()
    cfg.date_to = parser.get("extraction", "date_to", fallback="").strip()
    cfg.date_filter = DateRangeFilter(date_from=cfg.date_from, date_to=cfg.date_to)
    raw_ignored: str = parser.get(
        "extraction",
        "ignored_dirs",
        fallback=(
            "extracted_texts, anonymized_results, output_contacts, audits, "
            "pack_avocat, retour_ia_brut, retour_ia_nominatif, "
            "data, docs, venv, .venv, .git, __pycache__, common, tools, tests"
        ),
    )
    cfg.ignored_dirs = {d.strip() for d in raw_ignored.split(",") if d.strip()}
