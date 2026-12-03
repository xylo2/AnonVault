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
    """
    Gère le tableau de bord d'audit, la recherche d'occurrences Avant/Après,
    la validation ou l'exclusion des candidats et la résolution des pièces sélectionnées par l'IA.
    """

    @staticmethod
    def load_dashboard_stats(paths: Dict[str, str]) -> Dict[str, Any]:
        """Fonction load_dashboard_stats."""
        state_file: str = os.path.join(paths["results_dir"], ".anonymization_state.json")
        if os.path.isfile(state_file):
            try:
                with open(state_file, "r", encoding="utf-8") as f_st:
                    payload = json.load(f_st)
                if isinstance(payload, dict) and isinstance(payload.get("stats_anonymisation"), dict):
                    return dict(payload["stats_anonymisation"])
            except (OSError, json.JSONDecodeError):
                pass
        return {}

    @staticmethod
    def _build_candidate_search_pattern(candidate: str) -> Pattern[str]:
        """Construit un motif insensible aux accents, tirets et ordre Prénom/Nom."""
        norm_cand: str = SharedCoreUtils.strip_accents(candidate.strip().lower())
        tokens: List[str] = [t for t in re.split(r"[\s\-_]+", norm_cand) if t]
        if not tokens:
            return re.compile(r"(?!x)x")
        sep: str = r"[\s\-_]+"
        variants: List[str] = [sep.join(re.escape(t) for t in tokens)]
        if len(tokens) == 2 and tokens[0] != tokens[1]:
            variants.append(sep.join(re.escape(t) for t in reversed(tokens)))
        joined: str = "|".join(variants)
        return re.compile(rf"(?<![A-Za-z0-9_])(?:{joined})(?![A-Za-z0-9_])", re.IGNORECASE)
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

    @staticmethod
    def load_audit_candidates(paths: Dict[str, str]) -> List[Tuple[str, str]]:
        """Fonction load_audit_candidates."""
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
    def count_candidate_occurrences(
        cls, paths: Dict[str, str], candidate: str
    ) -> int:
        """Compte le nombre réel d'occurrences d'un candidat dans transcriptions_dir."""
        trans_dir: str = paths.get("transcriptions_dir", "")
        files = cls._iter_transcription_files(trans_dir)
        if not candidate or not files:
            return 0
        pattern = cls._build_candidate_search_pattern(candidate)
        total: int = 0
        for full_p in files:
            try:
                with open(full_p, "r", encoding="utf-8", errors="ignore") as f_t:
                    norm_txt: str = SharedCoreUtils.strip_accents(f_t.read().lower())
                total += len(pattern.findall(norm_txt))
            except OSError:
                continue
        return total
    @classmethod
    def load_audit_occurrences(
        cls, paths: Dict[str, str], candidate: str, alias: str = ""
    ) -> List[Dict[str, str]]:
        """Recherche les occurrences réelles d'un candidat dans transcriptions_dir."""
        trans_dir: str = paths.get("transcriptions_dir", "")
        files = cls._iter_transcription_files(trans_dir)
        if not candidate or not files:
            return []
        pattern = cls._build_candidate_search_pattern(candidate)
        replacement_lbl: str = alias.strip() or f"{candidate.strip()[:1].upper()}."
        occurrences: List[Dict[str, str]] = []
        for full_p in files:
            try:
                with open(full_p, "r", encoding="utf-8", errors="ignore") as f_t:
                    lines: List[str] = f_t.read().splitlines()
            except OSError:
                continue
            for idx, line in enumerate(lines):
                norm_ln: str = SharedCoreUtils.strip_accents(line.lower())
                m_hit = pattern.search(norm_ln)
                if not m_hit:
                    continue
                matched_raw: str = line[m_hit.start() : m_hit.end()] or candidate
                start: int = max(0, idx - 2)
                end: int = min(len(lines), idx + 3)
                raw_excerpt: str = "\n".join(lines[start:end])
                anon_excerpt: str = re.sub(
                    re.escape(matched_raw), replacement_lbl, raw_excerpt, flags=re.IGNORECASE
                )
                occurrences.append({
                    "file_label": os.path.relpath(full_p, trans_dir),
                    "line_num": str(idx + 1),
                    "matched_term": matched_raw,
                    "raw_excerpt": raw_excerpt,
                    "anon_excerpt": anon_excerpt,
                })
                if len(occurrences) >= 25:
                    return occurrences
        return occurrences

    @staticmethod
    def remove_candidate_from_audit_files(paths: Dict[str, str], candidate: str) -> None:
        """Fonction remove_candidate_from_audit_files."""
        target_low: str = candidate.strip().lower()
        for key in ("audit_copy_file", "audit_report_file"):
            fpath: str = paths.get(key, "")
            if not fpath or not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "r", encoding="utf-8", errors="ignore") as f_in:
                    lines: List[str] = f_in.readlines()
                kept: List[str] = [
                    ln for ln in lines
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
    def approve_audit_mask(cls, paths: Dict[str, str], candidate: str, alias: str) -> None:
        """Fonction approve_audit_mask."""
        clean_cand: str = candidate.strip()
        if not clean_cand:
            return
        tokens: List[str] = [t for t in clean_cand.split() if t]
        first_tok: str = next(iter(tokens), clean_cand)
        final_alias: str = alias.strip() or (f"{first_tok} {tokens[-1][:1].upper()}." if len(tokens) >= 2 else f"{clean_cand[:1].upper()}.")
        os.makedirs(os.path.dirname(paths["manual_contacts_file"]), exist_ok=True)
        with open(paths["manual_contacts_file"], "a", encoding="utf-8") as f_man:
            f_man.write(f"{clean_cand} = {final_alias}\n")
        cls.remove_candidate_from_audit_files(paths, clean_cand)

    @classmethod
    def exclude_audit_false_positive(cls, paths: Dict[str, str], candidate: str) -> None:
        """Fonction exclude_audit_false_positive."""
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
    def resolve_ai_cited_pieces_details(
        paths: Dict[str, str], raw_ai_text: str
    ) -> List[Dict[str, Any]]:
        """Résout chaque référence anonymisée citée par l'IA vers ses fichiers réels."""
        ws_root: str = paths["workspace_root"]
        trans_dir: str = paths["transcriptions_dir"]
        mapping_lookup: Dict[str, Dict[str, str]] = {}
        for map_path in (
            paths.get("mapping_file", ""),
            os.path.join(os.path.dirname(paths["audit_report_file"]), "source_files_mapping.json"),
        ):
            if not map_path or not os.path.isfile(map_path):
                continue
            try:
                with open(map_path, "r", encoding="utf-8") as f_m:
                    payload = json.load(f_m)
                files_map = payload.get("files", payload) if isinstance(payload, dict) else {}
                if isinstance(files_map, dict):
                    for k, meta in files_map.items():
                        if isinstance(meta, dict) and meta.get("extracted_file"):
                            mapping_lookup[str(k).strip().replace("\\", "/").lower()] = {
                                "extracted_file": str(meta.get("extracted_file") or ""),
                                "original_source_file": str(meta.get("original_source_file") or ""),
                            }
            except (OSError, json.JSONDecodeError):
                pass
        items: List[Dict[str, Any]] = []
        seen_ext: Set[str] = set()
        for raw_ln in (raw_ai_text or "").splitlines():
            for m in re.finditer(r"([^\s`\"':#<>|;*?]+\.txt)\b", raw_ln.strip(), re.IGNORECASE):
                rel_cand: str = m.group(1).replace("\\", "/").lstrip("./")
                rel_low: str = rel_cand.lower()
                meta_hit = mapping_lookup.get(rel_low)
                if meta_hit is None:
                    meta_hit = next((v for k_low, v in mapping_lookup.items() if k_low.endswith(rel_low)), None)
                ext_p: str = ""
                orig_p: str = ""
                if meta_hit:
                    ext_p = meta_hit.get("extracted_file", "")
                    orig_p = meta_hit.get("original_source_file", "")
                if not ext_p or not os.path.isfile(ext_p):
                    trimmed: str = re.sub(r"^extracted_texts/", "", rel_cand, flags=re.IGNORECASE)
                    for base, r_opt in ((ws_root, rel_cand), (trans_dir, rel_cand), (trans_dir, trimmed)):
                        cand_p: str = os.path.normpath(os.path.join(base, r_opt))
                        if os.path.isfile(cand_p):
                            ext_p = cand_p
                            break
                if not ext_p or not os.path.isfile(ext_p):
                    continue
                norm_ext: str = os.path.normpath(ext_p)
                if norm_ext.lower() in seen_ext:
                    continue
                seen_ext.add(norm_ext.lower())
                parent_per: str = os.path.basename(os.path.dirname(os.path.dirname(norm_ext)))
                period: str = (
                    parent_per
                    if re.fullmatch(r"20\d{2}-(?:0[1-9]|1[0-2])", parent_per)
                    else (DocumentTextUtils.detect_period_in_text(os.path.basename(norm_ext)) or "Date non précisée")
                )
                real_label: str = (
                    os.path.basename(orig_p)
                    if (orig_p and os.path.isfile(orig_p))
                    else os.path.basename(norm_ext)
                )
                items.append({
                    "anon_ref": rel_cand,
                    "extracted_file": norm_ext,
                    "original_source_file": os.path.normpath(orig_p) if orig_p else "",
                    "real_label": real_label,
                    "period": period,
                    "status": "Original disponible" if (orig_p and os.path.isfile(orig_p)) else "Transcription seule",
                    "selected": True,
                })
        return items

    @classmethod
    def resolve_ai_selected_extracted_files(cls, paths: Dict[str, str], raw_ai_text: str) -> Set[str]:
        """Retourne l'ensemble des chemins extraits cités dans le retour IA."""
        return {
            it["extracted_file"]
            for it in cls.resolve_ai_cited_pieces_details(paths, raw_ai_text)
        }
