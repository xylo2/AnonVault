# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Adaptateur workspace vers text_anonymizer.PdfVisualRedactor."""

import os
from typing import Optional, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")
from text_anonymizer.config import AnonymizerConfig as _CoreAnonConfig  # noqa: E402
from text_anonymizer.pdf_visual_redactor import (  # noqa: E402
    PdfVisualRedactor as _CorePdfRedactor,
)


class PdfVisualRedactor(_CorePdfRedactor):
    """Applique un caviardage noir irréversible sur les PDF du dossier."""

    def __init__(
        self, config: PipelineConfig, output_dir: Optional[str] = None
    ) -> None:
        """Initialise le caviardage avec la configuration du dossier actif."""
        self.ws_config: PipelineConfig = config
        core_cfg = _CoreAnonConfig(
            first_names_file=config.first_names_file,
            locations_file=config.locations_file,
            surname_collisions_file=config.surname_collisions_file,
            excluded_words_file=config.excluded_words_file,
            contacts_file=config.contacts_file,
            manual_contacts_file=config.manual_contacts_file,
            discovered_contacts_file=config.discovered_contacts_file,
            discovered_chats_file=config.discovered_chats_file,
            mask_ssn=config.mask_ssn,
            mask_financial_and_admin_ids=config.mask_financial_and_admin_ids,
            masked_birth_dates=list(config.masked_birth_dates),
            extra_locations=sorted(config.masked_locations),
        )
        target_dir: str = output_dir or os.path.join(
            config.results_dir, "pdf_caviardes"
        )
        super().__init__(config=core_cfg, output_dir=target_dir)

    def redact_all_pdfs(self) -> Tuple[int, int, str]:
        """Caviarde tous les PDF du dossier (internes et référencés)."""
        ws_root: str = os.path.dirname(os.path.abspath(self.ws_config.config_path))
        linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(
            self.ws_config.ignored_dirs
        )
        return self.redact_directory(
            self.ws_config.sources_dir,
            extra_files=linked_files,
            ignored_dirs=self.ws_config.ignored_dirs,
        )
