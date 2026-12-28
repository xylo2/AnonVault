# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Détection des supports externes/réseau et copie des sources référencées."""

import ctypes
import os
import re
import shutil
from typing import List, Tuple

_WIN_DRIVE_RE = re.compile(r"^([A-Za-z]:)[\\/]")


def extract_drive_prefix(raw_path: str) -> str:
    """Extrait la lettre de lecteur Windows (ex. 'E:') sur tout OS."""
    drive, _ = os.path.splitdrive(raw_path)
    if drive:
        return drive
    match = _WIN_DRIVE_RE.match(raw_path.strip())
    return match.group(1) if match else ""


def classify_storage_location(
    target_path: str, workspace_root: str = ""
) -> Tuple[bool, str]:
    """Indique si target_path est sur support externe/réseau et son libellé."""
    raw_str: str = str(target_path or "").strip()
    if raw_str.startswith("\\\\") or raw_str.startswith("//"):
        parts: List[str] = [p for p in raw_str.lstrip("\\/").split("\\") if p]
        if len(parts) <= 1 and "/" in raw_str.lstrip("/"):
            parts = [p for p in raw_str.lstrip("/").split("/") if p]
        return True, f"Réseau ({next(iter(parts), 'partage')})"
    if os.name == "nt":
        drive, _ = os.path.splitdrive(os.path.abspath(target_path))
        if drive:
            try:
                d_type: int = ctypes.windll.kernel32.GetDriveTypeW(drive + "\\")
                if d_type == 4:
                    return True, f"Lecteur réseau ({drive})"
                if d_type in (2, 5):
                    return True, f"Support externe ({drive})"
            except Exception:
                pass
    if workspace_root:
        ws_drv: str = extract_drive_prefix(workspace_root)
        tg_drv: str = extract_drive_prefix(raw_str)
        if ws_drv and tg_drv and ws_drv.lower() != tg_drv.lower():
            return True, f"Disque ({tg_drv})"
    return False, "Local"


def copy_paths_into_directory(source_paths: List[str], dest_dir: str) -> int:
    """Copie fichiers et dossiers sélectionnés vers le répertoire cible."""
    os.makedirs(dest_dir, exist_ok=True)
    copied: int = 0
    for raw_p in source_paths:
        if not raw_p or not os.path.exists(raw_p):
            continue
        src: str = os.path.abspath(raw_p)
        target: str = os.path.join(dest_dir, os.path.basename(src))
        try:
            if os.path.abspath(target) == src:
                continue
            if os.path.isdir(src):
                shutil.copytree(src, target, dirs_exist_ok=True)
                copied += 1
            elif os.path.isfile(src):
                shutil.copy2(src, target)
                copied += 1
        except OSError:
            continue
    return copied
