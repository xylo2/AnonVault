# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Synchronisation disque et comptage d'activité des carnets de contacts."""

import json
import os
from typing import Any, Callable, Dict, List, Set
from doc_anonymizer.contact_catalog_parser import normalize_phone_identifier
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager


def compute_contact_activity_counts(paths: Dict[str, str]) -> Dict[str, int]:
    """Agrège les volumes d'échanges SMS et Chats depuis les caches du dossier."""
    ws_root: str = paths.get("workspace_root") or os.path.dirname(paths["contacts_dir"])
    audits_dir: str = os.path.join(ws_root, "audits")
    counts: Dict[str, int] = {}
    for cache_fn, root_key, sub_key in (
        (".sms_numbers_cache.json", "stats", None),
        (".chats_filter_cache.json", "metas", "participants"),
    ):
        cp: str = os.path.join(audits_dir, cache_fn)
        if not os.path.isfile(cp):
            continue
        try:
            with open(cp, "r", encoding="utf-8") as f_c:
                raw = json.load(f_c).get(root_key)
            _accumulate_cache_entries(raw, sub_key, counts)
        except (OSError, json.JSONDecodeError):
            pass
    return counts


def _accumulate_cache_entries(raw: Any, sub_key: Any, counts: Dict[str, int]) -> None:
    """Cumule les compteurs SMS ou Chats lus depuis un fichier de cache JSON."""
    if isinstance(raw, dict):
        for num, info in raw.items():
            if isinstance(info, dict):
                k: str = normalize_phone_identifier(str(num)).lower()
                counts[k] = counts.get(k, 0) + int(info.get("count", 0))
    elif isinstance(raw, list):
        for meta in raw:
            if isinstance(meta, dict):
                cnt: int = int(meta.get("count", 0))
                for participant in meta.get(sub_key or "", []):
                    pk: str = str(participant).strip().lower()
                    if pk:
                        counts[pk] = counts.get(pk, 0) + cnt


def list_active_catalog_files(
    paths: Dict[str, str], is_catalog_fn: Callable[[str], bool]
) -> List[str]:
    """Retourne les fichiers carnets (.csv / .vcf) actifs (internes et liés)."""
    found: List[str] = []
    seen: Set[str] = set()
    for dir_key in ("input_contacts_dir", "sources_dir"):
        base_d: str = paths.get(dir_key, "")
        if not base_d or not os.path.isdir(base_d):
            continue
        for root_p, dirs, files in os.walk(base_d):
            dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")]
            for fn in sorted(files):
                if fn.startswith(".") or not fn.lower().endswith((".csv", ".vcf")):
                    continue
                fp: str = os.path.normpath(os.path.join(root_p, fn))
                nk: str = os.path.normcase(fp)
                if nk not in seen and is_catalog_fn(fp):
                    seen.add(nk)
                    found.append(fp)
    ws_root: str = paths.get("workspace_root") or os.path.dirname(paths["contacts_dir"])
    linked_files, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
    for fp in linked_files:
        nk = os.path.normcase(fp)
        if (
            nk not in seen
            and fp.lower().endswith((".csv", ".vcf"))
            and is_catalog_fn(fp)
        ):
            seen.add(nk)
            found.append(fp)
    return sorted(found)


def rewrite_filtered_contacts_txt(
    contacts_txt: str, removed_keys: Set[str], rebuilt: Dict[str, Any]
) -> None:
    """Met à jour contacts.txt en retirant les clés obsolètes et en fusionnant."""
    kept_contacts: Dict[str, str] = {}
    if os.path.isfile(contacts_txt):
        try:
            with open(contacts_txt, "r", encoding="utf-8", errors="ignore") as f_old:
                for raw_ln in f_old:
                    ln: str = raw_ln.strip()
                    if ln and not ln.startswith("#") and "=" in ln:
                        lk, rv = [x.strip() for x in ln.split("=", 1)]
                        if lk and rv and lk not in removed_keys:
                            kept_contacts[lk] = rv
        except OSError:
            pass
    for ident, info in rebuilt.items():
        if isinstance(info, dict) and info.get("alias"):
            kept_contacts[ident] = str(info["alias"]).strip()
    with open(contacts_txt, "w", encoding="utf-8") as f_ct:
        for ident, alias_val in sorted(
            kept_contacts.items(), key=lambda x: next(iter(x)).lower()
        ):
            f_ct.write(f"{ident} = {alias_val}\n")


def load_json_dict_safe(file_path: str) -> Dict[str, Any]:
    """Lit un dictionnaire JSON depuis file_path ou retourne {} en cas d'erreur."""
    if not os.path.isfile(file_path):
        return {}
    try:
        with open(file_path, "r", encoding="utf-8") as f_in:
            loaded = json.load(f_in)
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}
