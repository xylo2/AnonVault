# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Lecture et sauvegarde des paramètres d'un dossier de travail dans config.ini."""

import configparser
import os
from typing import Any, Dict


class WorkspaceSettingsManager:
    """Lit et sauvegarde les paramètres d'extraction et d'anonymisation."""

    WHISPER_MODELS = ["tiny", "base", "small", "medium"]

    @staticmethod
    def _load_anon_settings(cfg: configparser.ConfigParser) -> Dict[str, Any]:
        """Extrait les options de la section [anonymization] et [anonymizer]."""
        raw_tokens: int = cfg.getint("anonymization", "max_batch_tokens", fallback=0)
        if raw_tokens <= 0:
            raw_bytes: int = cfg.getint(
                "anonymization", "max_batch_bytes", fallback=240000
            )
            raw_tokens = max(4000, raw_bytes // 4)
        files_per_folder: int = max(
            0, cfg.getint("anonymization", "files_per_folder", fallback=10)
        )
        return {
            "masked_birth_dates": cfg.get(
                "anonymization", "masked_birth_dates", fallback=""
            ).strip(),
            "numbered_placeholders": cfg.getboolean(
                "anonymization", "numbered_placeholders", fallback=False
            ),
            "mask_ssn": cfg.getboolean("anonymization", "mask_ssn", fallback=True),
            "mask_addresses": cfg.getboolean(
                "anonymization", "mask_addresses", fallback=True
            ),
            "mask_financial_and_admin_ids": cfg.getboolean(
                "anonymization", "mask_financial_and_admin_ids", fallback=True
            ),
            "mask_urls": cfg.getboolean("anonymization", "mask_urls", fallback=True),
            "visual_pdf_redaction": cfg.getboolean(
                "anonymization", "visual_pdf_redaction", fallback=False
            ),
            "clean_metadata_before_export": cfg.getboolean(
                "anonymization", "clean_metadata_before_export", fallback=True
            ),
            "max_batch_tokens": raw_tokens,
            "files_per_folder": files_per_folder,
            "extra_locations": cfg.get(
                "anonymizer", "extra_locations", fallback=""
            ).strip(),
        }

    @classmethod
    def load_settings(cls, ini_path: str) -> Dict[str, Any]:
        """Charge les paramètres d'anonymisation et d'extraction depuis config.ini."""
        cfg = configparser.ConfigParser()
        if ini_path and os.path.isfile(ini_path):
            cfg.read(ini_path, encoding="utf-8")
        result = cls._load_anon_settings(cfg)
        whisper = cfg.get("extraction", "whisper_model", fallback="base").strip()
        result.update(
            {
                "enable_ocr": cfg.getboolean("extraction", "enable_ocr", fallback=True),
                "enable_audio": cfg.getboolean(
                    "extraction", "enable_audio", fallback=True
                ),
                "enable_diarization": cfg.getboolean(
                    "extraction", "enable_diarization", fallback=True
                ),
                "whisper_model": whisper or "base",
                "date_from": cfg.get("extraction", "date_from", fallback="").strip(),
                "date_to": cfg.get("extraction", "date_to", fallback="").strip(),
            }
        )
        return result

    @staticmethod
    def _write_anon_section(
        cfg: configparser.ConfigParser, values: Dict[str, Any]
    ) -> None:
        """Écrit les clés de la section [anonymization] dans le parseur INI."""
        bool_keys = (
            ("numbered_placeholders", False),
            ("mask_ssn", True),
            ("mask_addresses", True),
            ("mask_financial_and_admin_ids", True),
            ("mask_urls", True),
            ("visual_pdf_redaction", False),
            ("clean_metadata_before_export", True),
        )
        for key, default in bool_keys:
            flag = bool(values.get(key, default))
            cfg.set("anonymization", key, "true" if flag else "false")
        cfg.set(
            "anonymization",
            "masked_birth_dates",
            str(values.get("masked_birth_dates") or "").strip(),
        )
        raw_tok_str: str = str(values.get("max_batch_tokens") or "60000").strip()
        parsed_tok: int = int(raw_tok_str) if raw_tok_str.isdigit() else 60000
        safe_tokens: int = max(4000, parsed_tok)
        cfg.set("anonymization", "max_batch_tokens", str(safe_tokens))
        cfg.set("anonymization", "max_batch_bytes", str(safe_tokens * 4))
        raw_files: str = str(values.get("files_per_folder", 10)).strip()
        parsed_files: int = int(raw_files) if raw_files.isdigit() else 10
        cfg.set("anonymization", "files_per_folder", str(max(0, parsed_files)))

    @staticmethod
    def save_settings(ini_path: str, values: Dict[str, Any]) -> None:
        """Sauvegarde les paramètres d'anonymisation et d'extraction dans config.ini."""
        cfg = configparser.ConfigParser()
        if ini_path and os.path.isfile(ini_path):
            cfg.read(ini_path, encoding="utf-8")
        for sec in ("anonymization", "anonymizer", "extraction"):
            if not cfg.has_section(sec):
                cfg.add_section(sec)
        WorkspaceSettingsManager._write_anon_section(cfg, values)
        cfg.set(
            "anonymizer",
            "extra_locations",
            str(values.get("extra_locations") or "").strip(),
        )
        for ext_key, default in (
            ("enable_ocr", True),
            ("enable_audio", True),
            ("enable_diarization", True),
        ):
            cfg.set(
                "extraction",
                ext_key,
                "true" if values.get(ext_key, default) else "false",
            )
        cfg.set("extraction", "date_from", str(values.get("date_from") or "").strip())
        cfg.set("extraction", "date_to", str(values.get("date_to") or "").strip())
        wm: str = str(values.get("whisper_model") or "base").strip()
        cfg.set(
            "extraction",
            "whisper_model",
            wm if wm in WorkspaceSettingsManager.WHISPER_MODELS else "base",
        )
        with open(ini_path, "w", encoding="utf-8") as f_out:
            cfg.write(f_out)
