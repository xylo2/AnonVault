# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Adaptateur workspace vers text_anonymizer.TechnicalLogSanitizer."""

import os
from typing import List
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")
from text_anonymizer.log_sanitizer import (  # noqa: E402
    TechnicalLogSanitizer as _CoreLogSanitizer,
)


class TechnicalLogSanitizer(_CoreLogSanitizer):
    """Masque identités, coordonnées et identifiants sensibles dans les logs UI."""

    def __init__(self, ini_path: str = "") -> None:
        """Charge les règles de contacts et alias du dossier actif."""
        self.ini_path: str = ini_path
        super().__init__(rule_files=self._collect_rule_files())

    def _collect_rule_files(self) -> List[str]:
        """Liste les fichiers de règles du workspace pour l'indexation."""
        if not self.ini_path or not os.path.isfile(self.ini_path):
            return []
        cfg = PipelineConfig(self.ini_path)
        return [
            cfg.manual_contacts_file,
            cfg.contacts_file,
            cfg.discovered_contacts_file,
            cfg.discovered_chats_file,
        ]
