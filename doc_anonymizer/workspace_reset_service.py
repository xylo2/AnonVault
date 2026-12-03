# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Réinitialisation des sorties et caches d'un dossier sans perdre les réglages."""

import os
import shutil
from typing import Dict, List, Set


class WorkspaceResetService:
    """Purge transcriptions, résultats, caches et audits d'un dossier isolé."""

    GENERATED_SUBDIRS: tuple[str, ...] = (
        "filtered_exports",
        "pack_avocat",
        "dossier_complet_ia",
    )
    PRESERVED_AUDIT_FILES: Set[str] = {"ignored_duplicates.json"}

    @staticmethod
    def _clear_directory_contents(dir_path: str, keep_names: Set[str]) -> int:
        """Supprime le contenu d'un dossier tout en préservant keep_names."""
        if not dir_path or not os.path.isdir(dir_path):
            return 0
        removed: int = 0
        for entry in os.listdir(dir_path):
            if entry in keep_names:
                continue
            full_p: str = os.path.join(dir_path, entry)
            try:
                if os.path.isdir(full_p) and not os.path.islink(full_p):
                    shutil.rmtree(full_p, ignore_errors=True)
                else:
                    os.remove(full_p)
                removed += 1
            except OSError:
                continue
        return removed

    @classmethod
    def reset_processing_outputs(cls, paths: Dict[str, str]) -> int:
        """Supprime transcriptions, lots, exports et caches sans toucher aux réglages."""
        ws_root: str = paths.get("workspace_root", "")
        if not ws_root or not os.path.isdir(ws_root):
            return 0
        removed: int = 0
        for key in ("transcriptions_dir", "results_dir"):
            target_d: str = paths.get(key, "")
            if target_d and os.path.isdir(target_d):
                removed += cls._clear_directory_contents(target_d, set())
                os.makedirs(target_d, exist_ok=True)
        for sub in cls.GENERATED_SUBDIRS:
            sub_d: str = os.path.join(ws_root, sub)
            if os.path.isdir(sub_d):
                shutil.rmtree(sub_d, ignore_errors=True)
                removed += 1
        audit_rep: str = paths.get("audit_report_file", "")
        audits_dir: str = (
            os.path.dirname(audit_rep)
            if audit_rep
            else os.path.join(ws_root, "audits")
        )
        removed += cls._clear_directory_contents(
            audits_dir, cls.PRESERVED_AUDIT_FILES
        )
        os.makedirs(audits_dir, exist_ok=True)
        empty_copy: str = paths.get("audit_copy_file", "")
        if empty_copy:
            os.makedirs(os.path.dirname(empty_copy), exist_ok=True)
            open(empty_copy, "w", encoding="utf-8").close()
        return removed
