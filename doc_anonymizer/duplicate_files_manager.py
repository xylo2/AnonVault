# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Détection des fichiers doublons par extension, taille et empreinte SHA-256."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import threading
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.disk_cache_base import JsonDiskCacheStore
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class DuplicateFilesManager:
    """Détecte les fichiers identiques par typologie (extension, taille) et SHA-256."""

    def __init__(self, paths: Dict[str, str]) -> None:
        """Initialise le gestionnaire avec les chemins et le cache SHA-256."""
        self.paths: Dict[str, str] = paths
        self.workspace_root: str = paths.get("workspace_root") or os.path.dirname(
            paths.get("sources_dir", ".")
        )
        self.sources_dir: str = paths.get("sources_dir", "")
        audits_dir: str = os.path.join(self.workspace_root, "audits")
        self.selection_file: str = os.path.join(audits_dir, "ignored_duplicates.json")
        self.cache_file: str = os.path.join(audits_dir, ".sha256_cache.json")

    @staticmethod
    def compute_sha256(file_path: str, chunk_size: int = 65536) -> str:
        """Calcule l'empreinte SHA-256 d'un fichier par blocs."""
        return JsonDiskCacheStore.compute_file_sha256(file_path, chunk_size=chunk_size)

    @staticmethod
    def format_size_display(size_bytes: int) -> str:
        """Formate une taille en octets sous forme lisible (Ko / Mo)."""
        if size_bytes >= 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} Mo"
        if size_bytes >= 1024:
            return f"{max(1, size_bytes // 1024)} Ko"
        return f"{size_bytes} o"

    def _load_hash_cache(self) -> Dict[str, List[Any]]:
        """Charge le cache disque des empreintes SHA-256 ([taille, mtime, sha256])."""
        raw = JsonDiskCacheStore.read_json_dict(self.cache_file)
        clean: Dict[str, List[Any]] = {}
        for k, v in raw.items():
            if (
                isinstance(v, list)
                and len(v) == 3
                and isinstance(v[0], int)
                and isinstance(v[1], int)
                and isinstance(v[2], str)
            ):
                clean[str(k)] = v
        return clean

    def _save_hash_cache(self, cache: Dict[str, List[Any]]) -> None:
        """Sauvegarde atomiquement le cache des empreintes SHA-256."""
        JsonDiskCacheStore.write_json_atomic(self.cache_file, cache)

    def load_ignored_paths(self) -> Set[str]:
        """Charge les chemins normalisés des doublons marqués à ignorer."""
        if not os.path.isfile(self.selection_file):
            return set()
        try:
            with open(self.selection_file, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
            raw_list = (
                payload.get("ignored_paths", []) if isinstance(payload, dict) else []
            )
            return {
                os.path.normcase(os.path.normpath(str(p)))
                for p in raw_list
                if str(p).strip()
            }
        except (OSError, json.JSONDecodeError):
            return set()

    def save_selection(self, items: List[Dict[str, Any]]) -> Tuple[int, int]:
        """Enregistre la sélection des doublons conservés et ignorés."""
        ignored: List[str] = [
            os.path.normpath(str(it["path"]))
            for it in items
            if not it.get("selected") and it.get("path")
        ]
        kept_count: int = sum(1 for it in items if it.get("selected"))
        os.makedirs(os.path.dirname(self.selection_file), exist_ok=True)
        DocumentTextUtils.atomic_write_text(
            self.selection_file,
            json.dumps({"ignored_paths": ignored}, ensure_ascii=False, indent=2),
        )
        return kept_count, len(ignored)

    def _collect_candidates(self) -> List[Tuple[str, str]]:
        """Inventorie les fichiers copiés et liés sans doublon de chemin."""
        candidates: List[Tuple[str, str]] = []
        seen_paths: Set[str] = set()
        if self.sources_dir and os.path.isdir(self.sources_dir):
            for root_dir, dir_names, file_names in os.walk(self.sources_dir):
                dir_names[:] = [d for d in sorted(dir_names) if not d.startswith(".")]
                for file_name in sorted(file_names):
                    if file_name.startswith("."):
                        continue
                    full_p: str = os.path.normpath(os.path.join(root_dir, file_name))
                    norm_p: str = os.path.normcase(full_p)
                    if norm_p not in seen_paths:
                        seen_paths.add(norm_p)
                        candidates.append((full_p, "copied"))
        linked_files, _ = LinkedSourcesManager(self.workspace_root).expand_linked_files(
            set()
        )
        for linked_p in linked_files:
            norm_p = os.path.normcase(linked_p)
            if norm_p not in seen_paths:
                seen_paths.add(norm_p)
                candidates.append((linked_p, "linked"))
        return candidates

    def _group_by_type_and_size(self) -> List[List[Tuple[str, str]]]:
        """
        Partitionne les fichiers candidats par (extension, taille) avec >= 2 éléments.
        """
        by_type_and_size: Dict[Tuple[str, int], List[Tuple[str, str]]] = {}
        for full_p, origin in self._collect_candidates():
            try:
                file_size: int = os.path.getsize(full_p)
            except OSError:
                continue
            if file_size > 0:
                _, raw_ext = os.path.splitext(full_p)
                by_type_and_size.setdefault((raw_ext.lower(), file_size), []).append(
                    (full_p, origin)
                )
        groups: List[List[Tuple[str, str]]] = []
        for _, grp in sorted(by_type_and_size.items()):
            if len(grp) >= 2:
                groups.append(grp)
        return groups

    def _filter_uncached_paths(
        self,
        candidate_groups: List[List[Tuple[str, str]]],
        hash_cache: Dict[str, List[Any]],
    ) -> List[str]:
        """Retourne uniquement les chemins absents ou modifiés dans le cache SHA-256."""
        to_hash: List[str] = []
        for grp in candidate_groups:
            for fp, _ in grp:
                try:
                    st = os.stat(fp)
                except OSError:
                    continue
                k: str = os.path.normcase(os.path.abspath(fp))
                entry = hash_cache.get(k)
                if (
                    isinstance(entry, list)
                    and len(entry) == 3
                    and entry[0] == int(st.st_size)
                    and entry[1] == int(st.st_mtime_ns)
                    and isinstance(entry[2], str)
                ):
                    continue
                to_hash.append(fp)
        return to_hash

    def _hash_candidates_parallel(
        self,
        paths_to_hash: List[str],
        hash_cache: Dict[str, List[Any]],
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> bool:
        """Calcule en parallèle (max 4 threads) les empreintes SHA-256."""
        if not paths_to_hash:
            return False
        total: int = len(paths_to_hash)
        workers: int = min(total, max(1, min(4, os.cpu_count() or 2)))
        lock = threading.Lock()
        busy: Set[int] = set()
        slots: Dict[int, str] = {}
        dirty: bool = False
        done_cnt: int = 0

        def _worker(fp: str) -> Tuple[str, str]:
            """Calcule le SHA-256 d'un fichier avec emplacement de thread fixe."""
            with lock:
                slot_idx: int = next(i for i in range(workers) if i not in busy)
                busy.add(slot_idx)
                slots[slot_idx] = f"[Thread {slot_idx + 1}] {os.path.basename(fp)}"
                if callable(on_slots):
                    on_slots(dict(slots))
            try:
                return fp, self.compute_sha256(fp)
            finally:
                with lock:
                    slots[slot_idx] = (
                        f"[Thread {slot_idx + 1}] Travaux terminés sur cette partie"
                    )
                    busy.discard(slot_idx)
                    if callable(on_slots):
                        on_slots(dict(slots))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_worker, fp) for fp in paths_to_hash]
            for fut in as_completed(futs):
                fp, digest = fut.result()
                done_cnt += 1
                if digest:
                    st = os.stat(fp)
                    k: str = os.path.normcase(os.path.abspath(fp))
                    hash_cache[k] = [int(st.st_size), int(st.st_mtime_ns), digest]
                    dirty = True
                if callable(on_progress):
                    on_progress(done_cnt, total)
        return dirty

    def _build_duplicate_entries(
        self,
        candidate_groups: List[List[Tuple[str, str]]],
        hash_cache: Dict[str, List[Any]],
    ) -> List[Dict[str, Any]]:
        """Assemble les fiches doublons triées à partir des empreintes validées."""
        ignored_saved: Set[str] = self.load_ignored_paths()
        has_saved: bool = os.path.isfile(self.selection_file)
        results: List[Dict[str, Any]] = []
        group_idx: int = 0
        for group in candidate_groups:
            by_hash: Dict[str, List[Tuple[str, str]]] = {}
            for full_p, origin in group:
                entry = hash_cache.get(os.path.normcase(os.path.abspath(full_p)))
                if isinstance(entry, list) and len(entry) == 3 and entry[2]:
                    by_hash.setdefault(str(entry[2]), []).append((full_p, origin))
            for digest, same_items in by_hash.items():
                if len(same_items) < 2:
                    continue
                group_idx += 1
                gid: str = f"Groupe {group_idx:02d}"
                same_items.sort(
                    key=lambda item: (0 if item[1] == "copied" else 1, item[0].lower())
                )
                for idx_in_grp, (fp, origin) in enumerate(same_items):
                    is_sel: bool = (
                        (os.path.normcase(fp) not in ignored_saved)
                        if has_saved
                        else (idx_in_grp == 0)
                    )
                    f_sz: int = os.path.getsize(fp)
                    results.append(
                        {
                            "group_id": gid,
                            "path": fp,
                            "filename": os.path.basename(fp),
                            "origin": origin,
                            "size": f_sz,
                            "size_display": self.format_size_display(f_sz),
                            "sha256": digest,
                            "selected": is_sel,
                        }
                    )
        return results

    def find_duplicate_items(
        self,
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """Regroupe les doublons par (extension, taille) puis SHA-256."""
        candidate_groups = self._group_by_type_and_size()
        hash_cache = self._load_hash_cache()
        to_hash = self._filter_uncached_paths(candidate_groups, hash_cache)
        if self._hash_candidates_parallel(
            to_hash, hash_cache, on_progress=on_progress, on_slots=on_slots
        ):
            self._save_hash_cache(hash_cache)
        return self._build_duplicate_entries(candidate_groups, hash_cache)
