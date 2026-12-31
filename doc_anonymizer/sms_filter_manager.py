# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Détection et filtrage des sauvegardes SMS (.xml) via DocumentExtractor."""

from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import shutil
import threading
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from doc_anonymizer.contact_csv_importer import (
    ContactCatalogImporter,
    normalize_phone_identifier,
)
from doc_anonymizer.disk_cache_base import JsonDiskCacheStore
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils


class SmsFilterManager:
    """Gère la détection des sauvegardes SMS (.xml), le cache et le filtrage."""

    def __init__(self, paths: Dict[str, str], importer: ContactCatalogImporter) -> None:
        """Initialise le gestionnaire de filtres SMS."""
        self.paths: Dict[str, str] = paths
        self.importer: ContactCatalogImporter = importer

    @staticmethod
    def _canonical_phone(raw_phone: str) -> str:
        """Normalise un numéro SMS au format canonique FR 0XXXXXXXXX ou +CCXXXX."""
        norm: str = normalize_phone_identifier(raw_phone)
        if not norm:
            return ""
        any_p: str = DocumentTextUtils.normalize_any_phone(norm)
        return any_p if any_p else norm

    @staticmethod
    def is_short_number(phone: str) -> bool:
        """Indique si un identifiant SMS est un numéro court (4-7 chiffres)."""
        clean: str = (phone or "").strip()
        if not clean or "@" in clean:
            return False
        if any(ch.isalpha() for ch in clean):
            return True
        digits: str = re.sub(r"\D", "", clean)
        if not digits:
            return False
        return len(digits) < 9 if clean.startswith("+") else len(digits) < 8

    @staticmethod
    def is_sms_backup_xml(xml_path: str) -> bool:
        """Vérifie si un fichier .xml est un export SMS/MMS."""
        if (
            not xml_path
            or not os.path.isfile(xml_path)
            or not xml_path.lower().endswith(".xml")
        ):
            return False
        try:
            with open(xml_path, "r", encoding="utf-8", errors="ignore") as f_in:
                head: str = f_in.read(2048).lower()
            return any(tag in head for tag in ("<smses", "<sms ", "<mms "))
        except OSError:
            return False

    def known_phone_names_map(self) -> Dict[str, str]:
        """Associe chaque numéro connu à son libellé dans le carnet."""
        known: Dict[str, str] = {}
        for item in self.importer.load_filter_items():
            label: str = str(
                item.get("display_name") or item.get("alias") or ""
            ).strip()
            for ident in item.get("identifiers", list()):
                norm: str = self._canonical_phone(str(ident))
                if norm and "@" not in norm and label:
                    known[norm] = label
        return known

    def list_export_files(self) -> List[str]:
        """Liste les fichiers XML SMS valides (hors doublons ignorés)."""
        ignored_dups: Set[str] = DuplicateFilesManager(self.paths).load_ignored_paths()
        return LinkedSourcesManager.list_active_workspace_files(
            self.paths,
            excluded_paths=ignored_dups,
            predicate=lambda fp: (
                fp.lower().endswith(".xml") and self.is_sms_backup_xml(fp)
            ),
        )

    def import_export_file(self, source_xml_path: str, move: bool = False) -> str:
        """Déplace ou copie un fichier XML SMS vers sms_exports/."""
        dest_dir: str = os.path.join(self.paths["sources_dir"], "sms_exports")
        os.makedirs(dest_dir, exist_ok=True)
        if os.path.abspath(os.path.dirname(source_xml_path)) == os.path.abspath(
            dest_dir
        ):
            return source_xml_path
        dest_path: str = ContactCatalogImporter._unique_dest_path(
            dest_dir, os.path.basename(source_xml_path)
        )
        (shutil.move if move else shutil.copy2)(source_xml_path, dest_path)
        return dest_path

    def _get_cache_file_path(self) -> str:
        """Retourne le chemin vers le cache disque SMS."""
        ws_root: str = self.paths.get("workspace_root") or os.path.dirname(
            self.paths["contacts_dir"]
        )
        return os.path.join(ws_root, "audits", ".sms_numbers_cache.json")

    def _merge_xml_file_stats(
        self,
        stats: Dict[str, Dict[str, Any]],
        file_stats: Dict[str, Dict[str, Any]],
    ) -> None:
        """Agrège les compteurs de messages SMS d'un fichier dans le bilan."""
        for raw_num, info in file_stats.items():
            norm_num: str = self._canonical_phone(raw_num)
            if not norm_num:
                continue
            entry = stats.setdefault(
                norm_num, {"phone": norm_num, "name": "", "count": 0}
            )
            entry["count"] = int(entry["count"]) + int(info.get("count", 0))
            if not entry["name"] and info.get("name"):
                entry["name"] = str(info["name"])

    def _run_parallel_xml_scan(
        self,
        xml_files: List[str],
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Exécute l'inspection parallèle des sauvegardes XML SMS."""
        workers: int = min(len(xml_files), max(1, min(4, os.cpu_count() or 2)))
        lock = threading.Lock()
        busy: Set[int] = set()
        slots: Dict[int, str] = {}
        stats: Dict[str, Dict[str, Any]] = {}
        done_cnt: int = 0

        def _inspect_one(xml_p: str) -> Dict[str, Dict[str, Any]]:
            """Analyse un fichier XML SMS dans un emplacement de thread fixe."""
            with lock:
                slot_idx: int = next(i for i in range(workers) if i not in busy)
                busy.add(slot_idx)
                slots[slot_idx] = (
                    f"[Thread {slot_idx + 1}] Lecture {os.path.basename(xml_p)}..."
                )
                if callable(on_slots):
                    on_slots(dict(slots))
            try:
                return DocumentExtractor().inspect_sms_xml(xml_p)
            except Exception:
                return {}
            finally:
                with lock:
                    slots[slot_idx] = (
                        f"[Thread {slot_idx + 1}] Travaux terminés sur cette partie"
                    )
                    busy.discard(slot_idx)
                    if callable(on_slots):
                        on_slots(dict(slots))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = [pool.submit(_inspect_one, xp) for xp in xml_files]
            for fut in as_completed(futs):
                done_cnt += 1
                self._merge_xml_file_stats(stats, fut.result())
                if callable(on_progress):
                    on_progress(done_cnt, len(xml_files))
        return stats

    def _scan_xml_files_cached(
        self,
        xml_files: List[str],
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Inspecte en parallèle les exports SMS via DocumentExtractor."""
        sig = JsonDiskCacheStore.compute_files_signature(xml_files)
        cache_path: str = self._get_cache_file_path()
        cached_stats = JsonDiskCacheStore.load_valid_entry(
            cache_path, "signature", sig, "stats"
        )
        if isinstance(cached_stats, dict):
            return dict(cached_stats)
        if not xml_files:
            return {}
        stats = self._run_parallel_xml_scan(
            xml_files, on_progress=on_progress, on_slots=on_slots
        )
        if sig:
            JsonDiskCacheStore.write_json_atomic(
                cache_path, {"signature": sig, "stats": stats}
            )
        return stats

    def _read_whitelist_entries(self) -> List[str]:
        """Lit les entrées brutes de whitelist_contacts.json."""
        wl_file: str = os.path.join(
            self.paths["contacts_dir"], "whitelist_contacts.json"
        )
        if not os.path.isfile(wl_file):
            return []
        try:
            with open(wl_file, "r", encoding="utf-8") as f_wl:
                data = json.load(f_wl)
            return (
                [str(x).strip() for x in data if str(x).strip()]
                if isinstance(data, list)
                else []
            )
        except (OSError, json.JSONDecodeError):
            return []

    def load_number_filter_items(
        self,
        on_progress: Optional[Callable[[int, int], None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """Charge les numéros SMS détectés et leur état de sélection."""
        existing_wl: Set[str] = {
            self._canonical_phone(x) for x in self._read_whitelist_entries()
        }
        known_names: Dict[str, str] = self.known_phone_names_map()
        stats = self._scan_xml_files_cached(
            self.list_export_files(), on_progress=on_progress, on_slots=on_slots
        )
        items: List[Dict[str, Any]] = []
        sort_fn = lambda pair: (-int(pair[1].get("count", 0)), pair[0])
        for norm_num, info in sorted(stats.items(), key=sort_fn):
            short_flag: bool = self.is_short_number(norm_num)
            is_kept: bool = (
                (norm_num in existing_wl)
                if existing_wl
                else (norm_num in known_names and not short_flag)
            )
            resolved_name: str = known_names.get(norm_num) or str(
                info.get("name") or ""
            )
            default_lbl: str = (
                "[Numéro court / Automate]"
                if short_flag
                else "Correspondant SMS non enregistré"
            )
            disp_name: str = (
                f"[Numéro court] {resolved_name}"
                if (short_flag and resolved_name)
                else (resolved_name or default_lbl)
            )
            items.append(
                {
                    "phone": norm_num,
                    "display_name": disp_name,
                    "count": int(info.get("count", 0)),
                    "is_short": short_flag,
                    "selected": is_kept,
                }
            )
        return items

    def save_number_filter_selection(self, items: List[Dict[str, Any]]) -> int:
        """Enregistre la sélection des numéros SMS dans whitelist_contacts.json."""
        wl_file: str = os.path.join(
            self.paths["contacts_dir"], "whitelist_contacts.json"
        )
        current_entries: List[str] = self._read_whitelist_entries()
        managed_phones: Set[str] = {
            self._canonical_phone(str(it.get("phone") or "")) for it in items
        }
        kept_phones: List[str] = [
            self._canonical_phone(str(it.get("phone") or ""))
            for it in items
            if it.get("selected") and str(it.get("phone") or "").strip()
        ]
        preserved: List[str] = [
            val
            for val in current_entries
            if self._canonical_phone(val) not in managed_phones
        ]
        merged: List[str] = list(dict.fromkeys(preserved + kept_phones))
        JsonDiskCacheStore.write_json_atomic(wl_file, merged, indent=2)
        self.importer.sync_selected_extraction_file(merged)
        return len(kept_phones)
