# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module audit_review_service.py."""

import json
import os
import re
from typing import Any, Dict, List, Pattern, Set, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.text_utils import DocumentTextUtils


class AuditReviewService:
    """Gestion de l'audit résiduel, des aperçus et de la résolution IA."""

    _TRANSCRIPT_CACHE: Dict[str, Tuple[int, int, str, List[str]]] = {}

    @staticmethod
    def load_dashboard_stats(paths: Dict[str, str]) -> Dict[str, Any]:
        """Charge les statistiques d'anonymisation depuis l'état JSON."""
        state_file: str = os.path.join(
            paths["results_dir"], ".anonymization_state.json"
        )
        if os.path.isfile(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f_st:
                    payload = json.load(f_st)
                if isinstance(payload, dict) and isinstance(
                    payload.get("stats_anonymisation"), dict
                ):
                    return dict(payload["stats_anonymisation"])
            except (OSError, json.JSONDecodeError):
                pass
        return {}

    @staticmethod
    def _build_candidate_search_pattern(candidate: str) -> Pattern[str]:
        """Construit un motif insensible aux accents, tirets et ordre."""
        norm_cand: str = SharedCoreUtils.strip_accents(candidate.strip().lower())
        tokens: List[str] = [t for t in re.split(r"[\s\-_]+", norm_cand) if t]
        if not tokens:
            return re.compile(r"(?!x)x")
        sep: str = r"[\s\-_]+"
        variants: List[str] = [sep.join(re.escape(t) for t in tokens)]
        if len(tokens) == 2 and tokens[0] != tokens[1]:
            variants.append(sep.join(re.escape(t) for t in reversed(tokens)))
        joined: str = "|".join(variants)
        return re.compile(rf"(?<![A-Za-z0-9_])(?:{joined})(?![A-Za-z0-9_])", re.I)

    @classmethod
    def _iter_transcription_files(cls, trans_dir: str) -> List[str]:
        """Liste les fichiers texte extraits valides dans transcriptions_dir."""
        if not trans_dir or not os.path.isdir(trans_dir):
            return []
        found: List[str] = []
        for rp, _, fs in os.walk(trans_dir):
            for fn in sorted(fs):
                if (
                    fn.startswith(".")
                    or fn in {"rapport_extraction.txt", "extraction_report.txt"}
                    or not fn.lower().endswith(".txt")
                ):
                    continue
                found.append(os.path.join(rp, fn))
        return found

    @classmethod
    def _read_transcription_cached(cls, full_p: str) -> Tuple[str, List[str]]:
        """Lit et met en cache le texte normalisé et les lignes d'un fichier."""
        try:
            st = os.stat(full_p)
            sig: Tuple[int, int] = (st.st_mtime_ns, st.st_size)
        except OSError:
            return ("", [])
        cached = cls._TRANSCRIPT_CACHE.get(full_p)
        if cached is not None and cached[0] == sig[0] and cached[1] == sig[1]:
            return (cached[2], cached[3])
        try:
            with open(full_p, "r", encoding="utf-8", errors="ignore") as f_t:
                raw_txt: str = f_t.read()
        except OSError:
            return ("", [])
        norm_txt: str = SharedCoreUtils.strip_accents(raw_txt.lower())
        lines: List[str] = raw_txt.splitlines()
        if len(cls._TRANSCRIPT_CACHE) > 2048:
            cls._TRANSCRIPT_CACHE.clear()
        cls._TRANSCRIPT_CACHE[full_p] = (sig[0], sig[1], norm_txt, lines)
        return (norm_txt, lines)

    @staticmethod
    def load_audit_candidates(paths: Dict[str, str]) -> List[Tuple[str, str]]:
        """Charge les paires (candidat, alias) depuis audit_copy_file."""
        copy_file: str = paths["audit_copy_file"]
        if not os.path.isfile(copy_file):
            return []
        candidates: List[Tuple[str, str]] = []
        try:
            with open(copy_file, "r", encoding="utf-8", errors="ignore") as f_in:
                for raw_ln in f_in:
                    ln: str = raw_ln.strip()
                    if not ln or ln.startswith("#") or "=" not in ln:
                        continue
                    left, right = [x.strip() for x in ln.split("=", 1)]
                    if left:
                        candidates.append((left, right))
        except OSError:
            pass
        return candidates

    @classmethod
    def count_candidate_occurrences(cls, paths: Dict[str, str], candidate: str) -> int:
        """Compte les occurrences réelles d'un candidat dans transcriptions_dir."""
        trans_dir: str = paths.get("transcriptions_dir", "")
        files = cls._iter_transcription_files(trans_dir)
        if not candidate or not files:
            return 0
        pattern = cls._build_candidate_search_pattern(candidate)
        total: int = 0
        for full_p in files:
            norm_txt, _ = cls._read_transcription_cached(full_p)
            if norm_txt:
                total += len(pattern.findall(norm_txt))
        return total

    @classmethod
    def _collect_file_occurrences(
        cls,
        full_p: str,
        trans_dir: str,
        pattern: Pattern[str],
        candidate: str,
        replacement_lbl: str,
        limit: int,
    ) -> List[Dict[str, str]]:
        """Extrait les extraits Avant/Après d'un fichier transcription."""
        norm_txt, lines = cls._read_transcription_cached(full_p)
        if not norm_txt or not pattern.search(norm_txt):
            return []
        hits: List[Dict[str, str]] = []
        for idx, line in enumerate(lines):
            m_hit = pattern.search(SharedCoreUtils.strip_accents(line.lower()))
            if not m_hit:
                continue
            matched_raw: str = line[m_hit.start() : m_hit.end()] or candidate
            raw_excerpt: str = "\n".join(
                lines[max(0, idx - 2) : min(len(lines), idx + 3)]
            )
            anon_excerpt: str = re.sub(
                re.escape(matched_raw), replacement_lbl, raw_excerpt, flags=re.I
            )
            hits.append(
                {
                    "file_label": os.path.relpath(full_p, trans_dir),
                    "line_num": str(idx + 1),
                    "matched_term": matched_raw,
                    "raw_excerpt": raw_excerpt,
                    "anon_excerpt": anon_excerpt,
                }
            )
            if len(hits) >= limit:
                break
        return hits

    @classmethod
    def load_audit_occurrences(
        cls, paths: Dict[str, str], candidate: str, alias: str = ""
    ) -> List[Dict[str, str]]:
        """Recherche les occurrences réelles d'un candidat."""
        trans_dir: str = paths.get("transcriptions_dir", "")
        files = cls._iter_transcription_files(trans_dir)
        if not candidate or not files:
            return []
        pattern = cls._build_candidate_search_pattern(candidate)
        rep_lbl: str = alias.strip() or f"{candidate.strip()[:1].upper()}."
        occurrences: List[Dict[str, str]] = []
        for full_p in files:
            rem: int = 25 - len(occurrences)
            if rem <= 0:
                break
            occurrences.extend(
                cls._collect_file_occurrences(
                    full_p, trans_dir, pattern, candidate, rep_lbl, rem
                )
            )
        return occurrences

    @staticmethod
    def remove_candidate_from_audit_files(
        paths: Dict[str, str], candidate: str
    ) -> None:
        """Supprime un candidat traité des fichiers d'audit."""
        target_low: str = candidate.strip().lower()
        for key in ("audit_copy_file", "audit_report_file"):
            fpath: str = paths.get(key, "")
            if not fpath or not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f_in:
                    lines: List[str] = f_in.readlines()
                kept: List[str] = [
                    ln
                    for ln in lines
                    if not (
                        "=" in ln
                        and not ln.lstrip().startswith("#")
                        and ln.split("=", 1)[0].strip().lower() == target_low
                    )
                ]
                with open(fpath, "w", encoding="utf-8") as f_out:
                    f_out.writelines(kept)
            except OSError:
                pass

    @classmethod
    def approve_audit_mask(
        cls, paths: Dict[str, str], candidate: str, alias: str
    ) -> None:
        """Ajoute une règle manuelle de masquage et purge l'audit."""
        clean_cand: str = candidate.strip()
        if not clean_cand:
            return
        tokens: List[str] = [t for t in clean_cand.split() if t]
        first_tok: str = next(iter(tokens), clean_cand)
        auto_al: str = (
            f"{first_tok} {tokens[-1][:1].upper()}."
            if len(tokens) >= 2
            else f"{clean_cand[:1].upper()}."
        )
        final_alias: str = alias.strip() or auto_al
        os.makedirs(os.path.dirname(paths["manual_contacts_file"]), exist_ok=True)
        with open(paths["manual_contacts_file"], "a", encoding="utf-8") as f_man:
            f_man.write(f"{clean_cand} = {final_alias}\n")
        cls.remove_candidate_from_audit_files(paths, clean_cand)

    @classmethod
    def exclude_audit_false_positive(
        cls, paths: Dict[str, str], candidate: str
    ) -> None:
        """Ajoute les mots d'un faux positif à excluded_words_file."""
        clean_cand: str = candidate.strip()
        if not clean_cand:
            return
        os.makedirs(os.path.dirname(paths["excluded_words_file"]), exist_ok=True)
        with open(paths["excluded_words_file"], "a", encoding="utf-8") as f_ex:
            for tok in clean_cand.split():
                if len(tok) >= 2:
                    f_ex.write(f"{tok.lower()}\n")
        cls.remove_candidate_from_audit_files(paths, clean_cand)

    @staticmethod
    def _load_mapping_lookup(paths: Dict[str, str]) -> Dict[str, Dict[str, str]]:
        """Charge l'index des fichiers extraits et sources originales."""
        lookup: Dict[str, Dict[str, str]] = {}
        for map_path in (
            paths.get("mapping_file", ""),
            os.path.join(
                os.path.dirname(paths["audit_report_file"]), "source_files_mapping.json"
            ),
        ):
            if not map_path or not os.path.isfile(map_path):
                continue
            try:
                with open(map_path, "r", encoding="utf-8") as f_m:
                    payload = json.load(f_m)
                files_map = (
                    payload.get("files", payload) if isinstance(payload, dict) else {}
                )
                if isinstance(files_map, dict):
                    for k, meta in files_map.items():
                        if isinstance(meta, dict) and meta.get("extracted_file"):
                            lookup[str(k).strip().replace("\\", "/").lower()] = {
                                "extracted_file": str(meta.get("extracted_file") or ""),
                                "original_source_file": str(
                                    meta.get("original_source_file") or ""
                                ),
                            }
            except (OSError, json.JSONDecodeError):
                pass
        return lookup

    @classmethod
    def resolve_ai_cited_pieces_details(
        cls, paths: Dict[str, str], raw_ai_text: str
    ) -> List[Dict[str, Any]]:
        """Résout chaque référence anonymisée citée par l'IA."""
        ws_root, trans_dir, lookup = (
            paths["workspace_root"],
            paths["transcriptions_dir"],
            cls._load_mapping_lookup(paths),
        )
        items, seen_ext = [], set()
        for raw_ln in (raw_ai_text or "").splitlines():
            for m in re.finditer(r"([^\s`\"':#<>|;*?]+\.txt)\b", raw_ln.strip(), re.I):
                rel_cand: str = m.group(1).replace("\\", "/").lstrip("./")
                hit = lookup.get(rel_cand.lower()) or next(
                    (v for k_l, v in lookup.items() if k_l.endswith(rel_cand.lower())),
                    None,
                )
                ext_p, orig_p = (
                    (hit.get("extracted_file", ""), hit.get("original_source_file", ""))
                    if hit
                    else ("", "")
                )
                if not ext_p or not os.path.isfile(ext_p):
                    trimmed = re.sub(r"^extracted_texts/", "", rel_cand, flags=re.I)
                    for base, r_o in (
                        (ws_root, rel_cand),
                        (trans_dir, rel_cand),
                        (trans_dir, trimmed),
                    ):
                        cand_p = os.path.normpath(os.path.join(base, r_o))
                        if os.path.isfile(cand_p):
                            ext_p = cand_p
                            break
                if (
                    not ext_p
                    or not os.path.isfile(ext_p)
                    or os.path.normpath(ext_p).lower() in seen_ext
                ):
                    continue
                norm_ext = os.path.normpath(ext_p)
                seen_ext.add(norm_ext.lower())
                parent_per = os.path.basename(
                    os.path.dirname(os.path.dirname(norm_ext))
                )
                period = (
                    parent_per
                    if re.fullmatch(r"20\d{2}-(?:0[1-9]|1[0-2])", parent_per)
                    else (
                        DocumentTextUtils.detect_period_in_text(
                            os.path.basename(norm_ext)
                        )
                        or "Date non précisée"
                    )
                )
                has_orig = bool(orig_p and os.path.isfile(orig_p))
                items.append(
                    {
                        "anon_ref": rel_cand,
                        "extracted_file": norm_ext,
                        "original_source_file": os.path.normpath(orig_p)
                        if orig_p
                        else "",
                        "real_label": os.path.basename(orig_p)
                        if has_orig
                        else os.path.basename(norm_ext),
                        "period": period,
                        "status": "Original disponible"
                        if has_orig
                        else "Transcription seule",
                        "selected": True,
                    }
                )
        return items

    @classmethod
    def resolve_ai_selected_extracted_files(
        cls, paths: Dict[str, str], raw_ai_text: str
    ) -> Set[str]:
        """Retourne les chemins extraits cités dans le retour IA."""
        return {
            it["extracted_file"]
            for it in cls.resolve_ai_cited_pieces_details(paths, raw_ai_text)
        }
