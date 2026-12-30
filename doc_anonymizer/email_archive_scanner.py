# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Indexation légère mise en cache des archives e-mails (.pst/.ost/.mbox/.eml/.msg)."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import threading
from typing import Any, Callable, Dict, Iterable, List, Optional
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.text_utils import DocumentTextUtils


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

    @staticmethod
    def _file_sig(file_path: str) -> List[Any]:
        """Retourne la signature [chemin_canonique, taille, mtime_ns]."""
        real_p: str = os.path.realpath(file_path)
        st = os.stat(real_p)
        return [real_p, int(st.st_size), int(st.st_mtime_ns)]

    @staticmethod
    def _load_cache_db(cache_path: str) -> Dict[str, Any]:
        """Charge le fichier JSON de cache s'il existe et est valide."""
        if not os.path.isfile(cache_path):
            return {}
        try:
            with open(cache_path, "r", encoding="utf-8") as f_in:
                loaded = json.load(f_in)
            return loaded if isinstance(loaded, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    @staticmethod
    def _save_cache_db(
        workspace_root: str, cache_path: str, cache_db: Dict[str, Any]
    ) -> None:
        """Écrit atomiquement le cache d'indexation e-mail sur disque."""
        if not workspace_root or not os.path.isdir(workspace_root):
            return
        try:
            os.makedirs(os.path.dirname(cache_path), exist_ok=True)
            DocumentTextUtils.atomic_write_text(
                cache_path, json.dumps(cache_db, ensure_ascii=False, indent=2)
            )
        except OSError:
            pass

    @classmethod
    def _read_cached_meta(
        cls, cache_path: str, norm_k: str, sig: List[Any]
    ) -> Optional[Dict[str, Any]]:
        """Retourne l'entrée de cache valide ou None."""
        with cls._CACHE_LOCK:
            cache_db = cls._load_cache_db(cache_path)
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
        """Retourne l'index {contacts, threads} depuis le cache ou DocumentExtractor."""
        empty: Dict[str, Any] = {
            "contacts": {},
            "contact_counts": {},
            "threads": [],
            "total_messages": 0,
        }
        if not cls.is_email_archive(file_path):
            return empty
        try:
            sig = cls._file_sig(file_path)
        except OSError:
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
            latest_db = cls._load_cache_db(cache_path)
            latest_db[norm_k] = {"signature": sig, "meta": meta}
            cls._save_cache_db(workspace_root, cache_path, latest_db)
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
        """Émet les emplacements fixes et la progression globale monotone."""
        with ctx["lock"]:
            done_cnt: int = len(ctx["done_labels"])
            snap_slots = dict(ctx["slot_texts"])
        total_targets: int = ctx["total_targets"]
        if callable(ctx["slots_cb"]):
            ctx["slots_cb"](snap_slots)
        if callable(ctx["parent_cb"]):
            ctx["parent_cb"](
                f"[{done_cnt}/{total_targets}] {detail_msg}",
                done_cnt,
                total_targets,
            )

    @classmethod
    def _inspect_parallel_worker(
        cls, workspace_root: str, fp: str, ctx: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Exécute inspect_cached sur un thread worker avec emplacement fixe."""
        slot_idx: int = cls._alloc_slot(ctx["lock"], ctx["busy_slots"], ctx["workers"])
        fname: str = os.path.basename(fp)

        def _wrapped_cb(msg: str, _cur: int = 0, _tot: int = 0) -> None:
            """Met à jour l'emplacement du thread et la progression globale."""
            with ctx["lock"]:
                ctx["slot_texts"][slot_idx] = f"[Thread {slot_idx + 1}] {msg}"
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
            ctx["slot_texts"].pop(slot_idx, None)
            ctx["busy_slots"].discard(slot_idx)
        cls._emit_parallel_step(ctx, "Finalisation...")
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
            "done_labels": [],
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
