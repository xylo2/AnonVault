# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestionnaire de fichiers et dossiers référencés (linked_sources.json)."""

import ctypes
import json
import os
import re
import shutil
from typing import Any, Dict, List, Set, Tuple
from doc_anonymizer.text_utils import DocumentTextUtils

_WIN_DRIVE_RE = re.compile(r"^([A-Za-z]:)[\\/]")


def _extract_drive_prefix(raw_path: str) -> str:
    """Extrait la lettre de lecteur Windows (ex. 'E:') sur tout OS."""
    drive, _ = os.path.splitdrive(raw_path)
    if drive:
        return drive
    match = _WIN_DRIVE_RE.match(raw_path.strip())
    return match.group(1) if match else ""


class LinkedSourcesManager:
    """Gère les fichiers et dossiers référencés avec cache mémoire et disque."""

    _MEMORY_CACHE: Dict[str, Tuple[Tuple[Any, ...], List[str], List[str]]] = {}

    def __init__(self, workspace_root: str) -> None:
        """Initialise le gestionnaire avec le dossier du workspace."""
        self.workspace_root: str = os.path.abspath(workspace_root)
        self.links_file: str = os.path.join(self.workspace_root, "linked_sources.json")
        self.cache_file: str = os.path.join(
            self.workspace_root, "audits", ".linked_files_cache.json"
        )

    def _invalidate_expand_cache(self) -> None:
        """Invalide le cache mémoire et disque des fichiers référencés."""
        prefix: str = os.path.normcase(self.workspace_root) + "|"
        stale_keys: List[str] = [k for k in self._MEMORY_CACHE if k.startswith(prefix)]
        for k in stale_keys:
            self._MEMORY_CACHE.pop(k, None)
        if os.path.isfile(self.cache_file):
            try:
                os.remove(self.cache_file)
            except OSError:
                pass

    def load_links(self) -> List[Dict[str, str]]:
        """Charge les chemins référencés depuis linked_sources.json."""
        if not os.path.isfile(self.links_file):
            return []
        try:
            with open(self.links_file, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
            items = payload.get("links", []) if isinstance(payload, dict) else []
            if not isinstance(items, list):
                return []
            valid: List[Dict[str, str]] = []
            for item in items:
                if isinstance(item, dict) and str(item.get("path") or "").strip():
                    raw_p: str = str(item["path"]).strip()
                    default_kind: str = "dir" if os.path.isdir(raw_p) else "file"
                    valid.append(
                        {
                            "path": os.path.normpath(raw_p),
                            "kind": str(item.get("kind") or default_kind),
                            "storage": str(item.get("storage") or "Local"),
                        }
                    )
            return valid
        except (OSError, json.JSONDecodeError):
            return []

    def save_links(self, links: List[Dict[str, str]]) -> None:
        """Sauvegarde atomiquement linked_sources.json et invalide le cache."""
        os.makedirs(self.workspace_root, exist_ok=True)
        payload: Dict[str, Any] = {"total_links": len(links), "links": links}
        DocumentTextUtils.atomic_write_text(
            self.links_file, json.dumps(payload, ensure_ascii=False, indent=2)
        )
        self._invalidate_expand_cache()

    @staticmethod
    def _is_same_or_child(candidate_norm: str, parent_dir_norm: str) -> bool:
        """Indique si candidate_norm est identique ou inclus dans parent."""
        if candidate_norm == parent_dir_norm:
            return True
        prefix: str = parent_dir_norm.rstrip(chr(92) + "/") + os.sep
        return candidate_norm.startswith(prefix)

    def add_links(self, paths_to_add: List[str], storage_label: str = "Local") -> int:
        """Ajoute des références en fusionnant enfants et dossiers parents."""
        existing: List[Dict[str, str]] = self.load_links()
        changed: bool = False
        added: int = 0
        ordered: List[str] = sorted(
            [p for p in paths_to_add if p and os.path.exists(p)],
            key=lambda p: (0 if os.path.isdir(p) else 1, len(os.path.abspath(p))),
        )
        for raw_path in ordered:
            abs_p: str = os.path.normpath(os.path.abspath(raw_path))
            norm_k: str = os.path.normcase(abs_p)
            is_dir: bool = os.path.isdir(abs_p)
            covered: bool = any(
                it.get("kind") == "dir"
                and self._is_same_or_child(
                    norm_k, os.path.normcase(os.path.abspath(it["path"]))
                )
                for it in existing
            )
            if covered:
                continue
            if is_dir:
                prev_len: int = len(existing)
                existing = [
                    it
                    for it in existing
                    if not self._is_same_or_child(
                        os.path.normcase(os.path.abspath(it["path"])), norm_k
                    )
                ]
                changed = changed or (len(existing) != prev_len)
            existing.append(
                {
                    "path": abs_p,
                    "kind": "dir" if is_dir else "file",
                    "storage": storage_label,
                }
            )
            added += 1
            changed = True
        if changed:
            self.save_links(existing)
        return added

    def remove_link(self, target_path: str) -> bool:
        """Retire une référence du fichier linked_sources.json."""
        norm_t: str = os.path.normcase(os.path.normpath(os.path.abspath(target_path)))
        existing: List[Dict[str, str]] = self.load_links()
        kept: List[Dict[str, str]] = [
            it
            for it in existing
            if os.path.normcase(os.path.abspath(it["path"])) != norm_t
        ]
        if len(kept) == len(existing):
            return False
        self.save_links(kept)
        return True

    def _compute_links_signature(
        self, links: List[Dict[str, str]], ignored_dirs: Set[str]
    ) -> Tuple[Any, ...]:
        """Calcule une empreinte rapide de linked_sources.json et des racines."""
        links_mt: int = 0
        if os.path.isfile(self.links_file):
            try:
                links_mt = int(os.stat(self.links_file).st_mtime_ns)
            except OSError:
                links_mt = 0
        roots_sig: List[Tuple[str, int]] = []
        for item in links:
            p_val: str = item.get("path", "")
            if not p_val:
                continue
            try:
                roots_sig.append((p_val, int(os.stat(p_val).st_mtime_ns)))
            except OSError:
                roots_sig.append((p_val, -1))
        return (links_mt, tuple(sorted(ignored_dirs)), tuple(roots_sig))

    def _read_disk_cache(
        self, sig_list: List[Any], mem_key: str, sig: Tuple[Any, ...]
    ) -> Tuple[bool, List[str], List[str]]:
        """Tente de relire la liste résolue depuis le cache disque."""
        if not os.path.isfile(self.cache_file):
            return False, [], []
        try:
            with open(self.cache_file, "r", encoding="utf-8") as f_c:
                data = json.load(f_c)
            if (
                isinstance(data, dict)
                and data.get("sig") == sig_list
                and isinstance(data.get("files"), list)
                and isinstance(data.get("missing"), list)
            ):
                f_l: List[str] = [str(x) for x in data["files"]]
                m_l: List[str] = [str(x) for x in data["missing"]]
                self._MEMORY_CACHE[mem_key] = (sig, f_l, m_l)
                return True, list(f_l), list(m_l)
        except (OSError, json.JSONDecodeError):
            pass
        return False, [], []

    @staticmethod
    def _walk_linked_items(
        links: List[Dict[str, str]], ignored_dirs: Set[str]
    ) -> Tuple[List[str], List[str]]:
        """Parcourt l'ensemble des fichiers et dossiers liés."""
        files: List[str] = []
        missing: List[str] = []
        seen: Set[str] = set()
        for item in links:
            p_val: str = item.get("path", "")
            if not p_val:
                continue
            if not os.path.exists(p_val):
                missing.append(p_val)
                continue
            if os.path.isfile(p_val):
                norm_f: str = os.path.normcase(os.path.abspath(p_val))
                if norm_f not in seen:
                    seen.add(norm_f)
                    files.append(os.path.normpath(os.path.abspath(p_val)))
            elif os.path.isdir(p_val):
                for r_dir, d_names, f_names in os.walk(p_val):
                    d_names[:] = [
                        d
                        for d in d_names
                        if d not in ignored_dirs and not d.startswith(".")
                    ]
                    for f_name in sorted(f_names):
                        if not f_name.startswith("."):
                            full_f: str = os.path.normpath(
                                os.path.abspath(os.path.join(r_dir, f_name))
                            )
                            norm_f = os.path.normcase(full_f)
                            if norm_f not in seen:
                                seen.add(norm_f)
                                files.append(full_f)
        return sorted(files), missing

    def expand_linked_files(
        self, ignored_dirs: Set[str]
    ) -> Tuple[List[str], List[str]]:
        """Résout les fichiers valides avec cache mémoire et disque."""
        links: List[Dict[str, str]] = self.load_links()
        if not links:
            return [], []
        sig: Tuple[Any, ...] = self._compute_links_signature(links, ignored_dirs)
        mem_key: str = f"{os.path.normcase(self.workspace_root)}|{hash(sig)}"
        cached_mem = self._MEMORY_CACHE.get(mem_key)
        if cached_mem is not None and cached_mem[0] == sig:
            return list(cached_mem[1]), list(cached_mem[2])
        sig_list: List[Any] = [sig[0], list(sig[1]), [[p, mt] for p, mt in sig[2]]]
        hit, f_cached, m_cached = self._read_disk_cache(sig_list, mem_key, sig)
        if hit:
            return f_cached, m_cached
        sorted_files, missing = self._walk_linked_items(links, ignored_dirs)
        self._MEMORY_CACHE[mem_key] = (sig, sorted_files, missing)
        try:
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)
            DocumentTextUtils.atomic_write_text(
                self.cache_file,
                json.dumps(
                    {"sig": sig_list, "files": sorted_files, "missing": missing}
                ),
            )
        except OSError:
            pass
        return list(sorted_files), list(missing)

    @staticmethod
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
            ws_drv: str = _extract_drive_prefix(workspace_root)
            tg_drv: str = _extract_drive_prefix(raw_str)
            if ws_drv and tg_drv and ws_drv.lower() != tg_drv.lower():
                return True, f"Disque ({tg_drv})"
        return False, "Local"

    @staticmethod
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
