# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestionnaire de fichiers et dossiers référencés (linked_sources.json)."""

import os
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.disk_cache_base import JsonDiskCacheStore
from doc_anonymizer.linked_sources_storage import (
    classify_storage_location as _classify_storage,
    copy_paths_into_directory as _copy_paths,
)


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
        payload = JsonDiskCacheStore.read_json_dict(self.links_file)
        items = payload.get("links", list())
        if not isinstance(items, list):
            return list()
        valid: List[Dict[str, str]] = list()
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

    def save_links(self, links: List[Dict[str, str]]) -> None:
        """Sauvegarde atomiquement linked_sources.json et invalide le cache."""
        payload: Dict[str, Any] = {"total_links": len(links), "links": links}
        JsonDiskCacheStore.write_json_atomic(self.links_file, payload, indent=2)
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
        roots_sig: List[Tuple[str, int]] = list()
        for item in links:
            p_val: str = item.get("path", "")
            if not p_val:
                continue
            try:
                roots_sig.append((p_val, int(os.stat(p_val).st_mtime_ns)))
            except OSError:
                roots_sig.append((p_val, -1))
        return (links_mt, tuple(sorted(ignored_dirs)), tuple(roots_sig))

    @staticmethod
    def _walk_directory(
        root_dir: str,
        ignored_dirs: Set[str],
        seen: Set[str],
        out_files: List[str],
    ) -> None:
        """Parcourt récursivement un dossier en ignorant les répertoires cachés."""
        for r_dir, d_names, f_names in os.walk(root_dir):
            d_names[:] = [
                d
                for d in sorted(d_names)
                if d not in ignored_dirs and not d.startswith(".")
            ]
            for f_name in sorted(f_names):
                if f_name.startswith("."):
                    continue
                full_f: str = os.path.normpath(
                    os.path.abspath(os.path.join(r_dir, f_name))
                )
                norm_f: str = os.path.normcase(full_f)
                if norm_f not in seen:
                    seen.add(norm_f)
                    out_files.append(full_f)

    @classmethod
    def _walk_linked_items(
        cls, links: List[Dict[str, str]], ignored_dirs: Set[str]
    ) -> Tuple[List[str], List[str]]:
        """Parcourt l'ensemble des fichiers et dossiers liés."""
        files: List[str] = list()
        missing: List[str] = list()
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
                cls._walk_directory(p_val, ignored_dirs, seen, files)
        return sorted(files), missing

    def expand_linked_files(
        self, ignored_dirs: Set[str]
    ) -> Tuple[List[str], List[str]]:
        """Résout les fichiers valides avec cache mémoire et disque."""
        links: List[Dict[str, str]] = self.load_links()
        if not links:
            return list(), list()
        sig: Tuple[Any, ...] = self._compute_links_signature(links, ignored_dirs)
        mem_key: str = f"{os.path.normcase(self.workspace_root)}|{hash(sig)}"
        cached_mem = self._MEMORY_CACHE.get(mem_key)
        if cached_mem is not None and cached_mem[0] == sig:
            return list(cached_mem[1]), list(cached_mem[2])
        sig_list: List[Any] = [sig[0], list(sig[1]), [[p, mt] for p, mt in sig[2]]]
        data = JsonDiskCacheStore.read_json_dict(self.cache_file)
        if (
            data.get("sig") == sig_list
            and isinstance(data.get("files"), list)
            and isinstance(data.get("missing"), list)
        ):
            f_l: List[str] = [str(x) for x in data["files"]]
            m_l: List[str] = [str(x) for x in data["missing"]]
            self._MEMORY_CACHE[mem_key] = (sig, f_l, m_l)
            return list(f_l), list(m_l)
        sorted_files, missing = self._walk_linked_items(links, ignored_dirs)
        self._MEMORY_CACHE[mem_key] = (sig, sorted_files, missing)
        JsonDiskCacheStore.write_json_atomic(
            self.cache_file,
            {"sig": sig_list, "files": sorted_files, "missing": missing},
        )
        return list(sorted_files), list(missing)

    @classmethod
    def list_active_workspace_files(
        cls,
        paths: Dict[str, str],
        ignored_dirs: Optional[Set[str]] = None,
        excluded_paths: Optional[Set[str]] = None,
        predicate: Optional[Callable[[str], bool]] = None,
    ) -> List[str]:
        """Énumère de façon centralisée les sources actives (sources_dir + liés)."""
        ign_dirs: Set[str] = ignored_dirs or set()
        excl_norm: Set[str] = {os.path.normcase(p) for p in (excluded_paths or set())}
        found: List[str] = list()
        seen: Set[str] = set()
        src_dir: str = paths.get("sources_dir", "")
        if src_dir and os.path.isdir(src_dir):
            cls._walk_directory(src_dir, ign_dirs, seen, found)
        ws_root: str = paths.get("workspace_root") or os.path.dirname(
            src_dir or paths.get("contacts_dir", "")
        )
        if ws_root:
            linked_files, _ = cls(ws_root).expand_linked_files(ign_dirs)
            for fp in linked_files:
                nk: str = os.path.normcase(fp)
                if nk not in seen:
                    seen.add(nk)
                    found.append(fp)
        result: List[str] = list()
        for fp in sorted(found):
            if os.path.normcase(fp) in excl_norm:
                continue
            if predicate is not None and not predicate(fp):
                continue
            result.append(fp)
        return result

    @staticmethod
    def classify_storage_location(
        target_path: str, workspace_root: str = ""
    ) -> Tuple[bool, str]:
        """Délègue la détection de support externe ou réseau."""
        return _classify_storage(target_path, workspace_root=workspace_root)

    @staticmethod
    def copy_paths_into_directory(source_paths: List[str], dest_dir: str) -> int:
        """Délègue la copie des fichiers et dossiers sélectionnés."""
        return _copy_paths(source_paths, dest_dir)
