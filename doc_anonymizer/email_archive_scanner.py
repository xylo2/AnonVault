# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Indexation légère mise en cache des archives e-mails (.pst/.ost/.mbox/.eml/.msg)."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import os
import threading
from typing import Any, Callable, Dict, Iterable, List, Optional
from doc_anonymizer.disk_cache_base import JsonDiskCacheStore
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor


class EmailArchiveIndexCache:
    """Met en cache disque les correspondants et fils d'archives e-mails."""

    EMAIL_EXTS = frozenset({".eml", ".mbox", ".msg", ".pst", ".ost"})
    _TLS = threading.local()
    _CACHE_LOCK = threading.Lock()
    _LAST_SUMMARY_BY_ROOT: Dict[str, str] = {}

    @classmethod
    def get_last_scan_summary(cls, workspace_root: str) -> str:
        """Retourne le bilan persistant de la dernière analyse d'archives mail."""
        if not workspace_root:
            return ""
        key: str = os.path.normcase(os.path.realpath(workspace_root))
        return cls._LAST_SUMMARY_BY_ROOT.get(key, "")

    @classmethod
    def set_progress_callback(
        cls,
        callback: Optional[Callable[..., None]],
        slots_callback: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> None:
        """Définit le rappel de progression et de slots sur le thread actif."""
        cls._TLS.progress_cb = callback
        cls._TLS.slots_cb = slots_callback

    @classmethod
    def notify_progress(cls, message: str, current: int = 0, total: int = 0) -> None:
        """Notifie le rappel de progression actif s'il existe."""
        cb = getattr(cls._TLS, "progress_cb", None)
        if callable(cb):
            try:
                cb(message, current, total)
            except TypeError:
                cb(message)
            except Exception:
                pass

    @classmethod
    def notify_worker_slots(cls, slots: Dict[int, str]) -> None:
        """Notifie l'état courant des emplacements fixes par thread."""
        cb = getattr(cls._TLS, "slots_cb", None)
        if callable(cb):
            try:
                cb(dict(slots))
            except Exception:
                pass

    @classmethod
    def is_email_archive(cls, file_path: str) -> bool:
        """Indique si le chemin désigne un fichier ou une archive e-mail."""
        if not file_path or not os.path.isfile(file_path):
            return False
        return os.path.splitext(file_path)[-1].lower() in cls.EMAIL_EXTS

    @classmethod
    def _read_cached_meta(
        cls, cache_path: str, norm_k: str, sig: List[Any]
    ) -> Optional[Dict[str, Any]]:
        """Retourne l'entrée de cache valide ou None."""
        with cls._CACHE_LOCK:
            cache_db = JsonDiskCacheStore.read_json_dict(cache_path)
            entry = cache_db.get(norm_k)
            if (
                isinstance(entry, dict)
                and entry.get("signature") == sig
                and isinstance(entry.get("meta"), dict)
                and "contacts" in entry["meta"]
            ):
                return entry["meta"]
        return None

    @classmethod
    def _run_extractor_with_progress(
        cls, file_path: str, fname: str
    ) -> Optional[Dict[str, Any]]:
        """Lance l'inspection d'une archive e-mail avec relais de progression."""
        inspect_fn = getattr(DocumentExtractor, "inspect_email_archive", None)
        if not callable(inspect_fn):
            return None

        def _on_msg_count(cnt: int, tot: int = 0) -> None:
            """Relaye l'inventaire ou la lecture des messages vers l'UI."""
            if tot < 0:
                msg = f"Inventaire {fname} : {-tot} messages repérés..."
                cls.notify_progress(msg, 0, 0)
            elif tot > 0:
                pct: int = min(100, int((cnt * 100) / tot))
                cls.notify_progress(
                    f"Lecture {fname} : {cnt} / {tot} messages ({pct} %)", cnt, tot
                )
            else:
                cls.notify_progress(
                    f"Lecture {fname} : {cnt} messages parcourus...", cnt, 0
                )

        try:
            meta = inspect_fn(file_path, on_progress=_on_msg_count)
        except TypeError:
            meta = inspect_fn(file_path)
        return meta if isinstance(meta, dict) else None

    @classmethod
    def inspect_cached(cls, workspace_root: str, file_path: str) -> Dict[str, Any]:
        """
        Retourne l'index {contacts, threads} depuis le cache SHA-256 ou l'extracteur.
        """
        empty: Dict[str, Any] = {
            "contacts": {},
            "contact_counts": {},
            "threads": list(),
            "total_messages": 0,
        }
        if not cls.is_email_archive(file_path):
            return empty
        sig = JsonDiskCacheStore.file_sha256_tuple(file_path)
        if sig is None:
            return empty
        cache_path: str = os.path.join(
            workspace_root, "audits", ".emails_index_cache.json"
        )
        norm_k: str = os.path.normcase(os.path.realpath(file_path))
        cached = cls._read_cached_meta(cache_path, norm_k, sig)
        if cached is not None:
            return cached
        fname: str = os.path.basename(file_path)
        cls.notify_progress(f"Ouverture de {fname}...", 0, 0)
        meta = cls._run_extractor_with_progress(file_path, fname)
        if meta is None:
            return empty
        with cls._CACHE_LOCK:
            latest_db = JsonDiskCacheStore.read_json_dict(cache_path)
            latest_db[norm_k] = {"signature": sig, "meta": meta}
            JsonDiskCacheStore.write_json_atomic(cache_path, latest_db, indent=2)
        return meta

    @classmethod
    def _alloc_slot(
        cls, lock: threading.Lock, busy_slots: set[int], max_slots: int
    ) -> int:
        """Alloue le premier emplacement fixe libre pour un thread."""
        with lock:
            for idx in range(max_slots):
                if idx not in busy_slots:
                    busy_slots.add(idx)
                    return idx
        return 0

    @classmethod
    def _emit_parallel_step(cls, ctx: Dict[str, Any], detail_msg: str) -> None:
        """Émet les emplacements ordonnés et le pourcentage global pondéré."""
        with ctx["lock"]:
            done_cnt: int = len(ctx["done_labels"])
            partials: float = sum(ctx["slot_ratios"].values())
            snap_slots = {k: ctx["slot_texts"][k] for k in sorted(ctx["slot_texts"])}
        total_targets: int = max(1, int(ctx["total_targets"]))
        weighted_cur: int = min(
            total_targets * 100, int(round((done_cnt + partials) * 100))
        )
        weighted_tot: int = total_targets * 100
        global_pct: int = min(100, int(round((weighted_cur * 100) / weighted_tot)))
        if callable(ctx["slots_cb"]):
            ctx["slots_cb"](snap_slots)
        if callable(ctx["parent_cb"]):
            title = (
                f"Indexation des archives ({done_cnt}/{total_targets} — {global_pct} %)"
            )
            ctx["parent_cb"](title, weighted_cur, weighted_tot)

    @classmethod
    def _inspect_parallel_worker(
        cls, workspace_root: str, fp: str, ctx: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Exécute inspect_cached sur un thread worker avec emplacement fixe."""
        slot_idx: int = cls._alloc_slot(ctx["lock"], ctx["busy_slots"], ctx["workers"])
        fname: str = os.path.basename(fp)

        def _wrapped_cb(msg: str, cur: int = 0, tot: int = 0) -> None:
            """Met à jour l'emplacement du thread et son avancement interne."""
            with ctx["lock"]:
                ctx["slot_texts"][slot_idx] = f"[Thread {slot_idx + 1}] {msg}"
                if tot > 0:
                    ctx["slot_ratios"][slot_idx] = min(0.99, max(0.0, cur / float(tot)))
            cls._emit_parallel_step(ctx, msg)

        cls.set_progress_callback(_wrapped_cb)
        try:
            _wrapped_cb(f"Ouverture de {fname}...", 0, 0)
            meta = cls.inspect_cached(workspace_root, fp)
        finally:
            cls.set_progress_callback(None)
        with ctx["lock"]:
            tot_m: int = int(meta.get("total_messages", 0) or 0)
            ctx["done_labels"].append(f"✓ {fname} ({tot_m} msgs)")
            ctx["slot_ratios"].pop(slot_idx, None)
            ctx["slot_texts"][slot_idx] = (
                f"[Thread {slot_idx + 1}] Travaux terminés sur cette partie"
            )
            ctx["busy_slots"].discard(slot_idx)
        cls._emit_parallel_step(ctx, "Consolidation des index...")
        return meta

    @classmethod
    def inspect_many_cached(
        cls, workspace_root: str, file_paths: Iterable[str]
    ) -> Dict[str, Dict[str, Any]]:
        """Indexe en parallèle plusieurs archives e-mails avec slots fixes."""
        targets: List[str] = [fp for fp in file_paths if cls.is_email_archive(fp)]
        if not targets:
            return {}
        workers: int = min(len(targets), max(1, min(4, os.cpu_count() or 2)))
        ctx: Dict[str, Any] = {
            "lock": threading.Lock(),
            "busy_slots": set(),
            "slot_texts": {},
            "slot_ratios": {},
            "done_labels": list(),
            "workers": workers,
            "total_targets": len(targets),
            "parent_cb": getattr(cls._TLS, "progress_cb", None),
            "slots_cb": getattr(cls._TLS, "slots_cb", None),
        }
        results: Dict[str, Dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_map = {
                pool.submit(cls._inspect_parallel_worker, workspace_root, fp, ctx): fp
                for fp in targets
            }
            for fut in as_completed(fut_map):
                results[fut_map[fut]] = fut.result()
        if workspace_root and ctx["done_labels"]:
            ws_k = os.path.normcase(os.path.realpath(workspace_root))
            cls._LAST_SUMMARY_BY_ROOT[ws_k] = (
                f"Archives analysées ({len(ctx['done_labels'])}) : "
                + ", ".join(ctx["done_labels"])
            )
        return results
