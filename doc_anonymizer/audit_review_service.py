# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module audit_review_service.py."""
import json
import os
import re
from typing import Any, Dict, List, Set, Tuple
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
    @staticmethod
    def load_audit_occurrences(paths: Dict[str, str], candidate: str) -> List[Dict[str, str]]:
        """Fonction load_audit_occurrences."""
        trans_dir: str = paths["transcriptions_dir"]
        results_dir: str = paths["results_dir"]
        if not candidate or not os.path.isdir(trans_dir):
            return []
        pattern = re.compile(rf"\b{re.escape(candidate.strip())}\b", re.IGNORECASE)
        anon_chunks: List[str] = []
        if os.path.isdir(results_dir):
            for rp, _, fs in os.walk(results_dir):
                for fn in sorted(fs):
                    if fn.endswith(".txt"):
                        try:
                            with open(os.path.join(rp, fn), "r", encoding="utf-8", errors="ignore") as f_a:
                                anon_chunks.append(f_a.read())
                        except OSError:
                            pass
        anon_full: str = "\n".join(anon_chunks)
        occurrences: List[Dict[str, str]] = []
        for rp, _, fs in os.walk(trans_dir):
            for fn in sorted(fs):
                if not fn.endswith(".txt"):
                    continue
                full_p: str = os.path.join(rp, fn)
                try:
                    with open(full_p, "r", encoding="utf-8", errors="ignore") as f_t:
                        lines: List[str] = f_t.read().splitlines()
                except OSError:
                    continue
                for idx, line in enumerate(lines):
                    if pattern.search(line):
                        start: int = max(0, idx - 2)
                        end: int = min(len(lines), idx + 3)
                        raw_excerpt: str = "\n".join(lines[start:end])
                        occurrences.append({
                            "file_label": os.path.relpath(full_p, trans_dir),
                            "line_num": str(idx + 1),
                            "raw_excerpt": raw_excerpt,
                            "anon_excerpt": anon_full if anon_full else raw_excerpt,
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
