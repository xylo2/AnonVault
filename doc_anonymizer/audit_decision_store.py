# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Persistance des décisions d'audit (masquage, exclusion, réinitialisation)."""

import os
from typing import Dict, List, Set, Tuple


class AuditDecisionStore:
    """Lit et met à jour les règles manuelles et mots exclus depuis l'Étape 7."""

    @staticmethod
    def load_decisions(paths: Dict[str, str]) -> Tuple[Dict[str, str], Set[str]]:
        """Charge les règles manuelles validées et les mots exclus du dossier."""
        masked_map: Dict[str, str] = {}
        man_path: str = paths.get("manual_contacts_file", "")
        if man_path and os.path.isfile(man_path):
            try:
                with open(man_path, "r", encoding="utf-8", errors="ignore") as f_m:
                    for raw_ln in f_m:
                        ln: str = raw_ln.strip()
                        if not ln or ln.startswith("#") or "=" not in ln:
                            continue
                        left, right = [x.strip() for x in ln.split("=", 1)]
                        if left:
                            masked_map[left.lower()] = right
            except OSError:
                pass
        excluded_words: Set[str] = set()
        ex_path: str = paths.get("excluded_words_file", "")
        if ex_path and os.path.isfile(ex_path):
            try:
                with open(ex_path, "r", encoding="utf-8", errors="ignore") as f_e:
                    for raw_ln in f_e:
                        ln = raw_ln.strip().lower()
                        if ln and not ln.startswith("#"):
                            excluded_words.add(ln)
            except OSError:
                pass
        return masked_map, excluded_words

    @staticmethod
    def remove_manual_rule(paths: Dict[str, str], clean_cand: str) -> None:
        """Retire une éventuelle règle manuelle existante pour ce candidat."""
        man_path: str = paths.get("manual_contacts_file", "")
        if not man_path or not os.path.isfile(man_path):
            return
        target_low: str = clean_cand.lower()
        try:
            with open(man_path, "r", encoding="utf-8", errors="ignore") as f_in:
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
            with open(man_path, "w", encoding="utf-8") as f_out:
                f_out.writelines(kept)
        except OSError:
            pass

    @staticmethod
    def remove_excluded_tokens(paths: Dict[str, str], clean_cand: str) -> None:
        """Retire les mots d'un candidat du fichier des exclusions locales."""
        ex_path: str = paths.get("excluded_words_file", "")
        if not ex_path or not os.path.isfile(ex_path):
            return
        toks_low: Set[str] = {t.lower() for t in clean_cand.split() if len(t) >= 2}
        if not toks_low:
            return
        try:
            with open(ex_path, "r", encoding="utf-8", errors="ignore") as f_in:
                lines: List[str] = f_in.readlines()
            kept: List[str] = [ln for ln in lines if ln.strip().lower() not in toks_low]
            with open(ex_path, "w", encoding="utf-8") as f_out:
                f_out.writelines(kept)
        except OSError:
            pass

    @classmethod
    def approve_mask(cls, paths: Dict[str, str], candidate: str, alias: str) -> None:
        """Ajoute ou met à jour une règle manuelle de masquage."""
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
        cls.remove_excluded_tokens(paths, clean_cand)
        cls.remove_manual_rule(paths, clean_cand)
        os.makedirs(os.path.dirname(paths["manual_contacts_file"]), exist_ok=True)
        with open(paths["manual_contacts_file"], "a", encoding="utf-8") as f_man:
            f_man.write(f"{clean_cand} = {final_alias}\n")

    @classmethod
    def exclude_false_positive(cls, paths: Dict[str, str], candidate: str) -> None:
        """Ajoute les mots d'un faux positif à excluded_words_file."""
        clean_cand: str = candidate.strip()
        if not clean_cand:
            return
        cls.remove_manual_rule(paths, clean_cand)
        cls.remove_excluded_tokens(paths, clean_cand)
        os.makedirs(os.path.dirname(paths["excluded_words_file"]), exist_ok=True)
        with open(paths["excluded_words_file"], "a", encoding="utf-8") as f_ex:
            for tok in clean_cand.split():
                if len(tok) >= 2:
                    f_ex.write(f"{tok.lower()}\n")

    @classmethod
    def reset_decision(cls, paths: Dict[str, str], candidate: str) -> None:
        """Remet un candidat en statut 'À vérifier'."""
        clean_cand: str = candidate.strip()
        if not clean_cand:
            return
        cls.remove_manual_rule(paths, clean_cand)
        cls.remove_excluded_tokens(paths, clean_cand)
