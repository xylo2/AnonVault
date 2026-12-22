# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Façade locale vers document_extractor.MetadataCleaner pour l'espace de travail."""

from typing import Any, Dict, List, Tuple
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DocumentExtractor", "document_extractor")
from document_extractor import MetadataCleaner as _CoreMetadataCleaner  # noqa: E402


class MetadataCleaner(_CoreMetadataCleaner):
    """Délègue l'inspection et la purge à DocumentExtractor avec support des liens."""

    @classmethod
    def _collect_linked_files(cls, workspace_root: str) -> List[str]:
        """
        Retourne les fichiers référencés en lecture seule dans l'espace de travail.
        """
        if not workspace_root:
            return []
        linked, _ = LinkedSourcesManager(workspace_root).expand_linked_files(set())
        return linked

    @classmethod
    def scan_workspace_sources(
        cls, sources_dir: str, workspace_root: str = ""
    ) -> List[Dict[str, Any]]:
        """Analyse les pièces du dossier et les liens externes ayant des métadonnées."""
        extra_files: List[str] = cls._collect_linked_files(workspace_root)
        return cls.scan_directory(sources_dir, extra_files=extra_files)

    @classmethod
    def clean_workspace_copies(
        cls, sources_dir: str, out_dir: str, workspace_root: str = ""
    ) -> Tuple[int, int, str]:
        """Génère des copies nettoyées des pièces supportées du dossier."""
        extra_files: List[str] = cls._collect_linked_files(workspace_root)
        return cls.clean_directory_copies(sources_dir, out_dir, extra_files=extra_files)
