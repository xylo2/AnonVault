# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Anonymisation des lignes du journal technique pour éviter toute fuite PII."""

import os
import re
from typing import Dict, List, Tuple
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.text_utils import DocumentTextUtils


class TechnicalLogSanitizer:
    """Masque identités, coordonnées et identifiants sensibles dans les logs UI."""

    _EMAIL_RE = re.compile(
        r"[A-Za-z0-9](?:[A-Za-z0-9.%+\-]*[A-Za-z0-9])?@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}"
    )
    _IBAN_RE = re.compile(
        r"[A-Z]{2}\d{2}(?:[\s\-]?[A-Z0-9]{4}){2,7}(?:[\s\-]?[A-Z0-9]{1,3})?"
    )
    _SSN_RE = re.compile(
        r"[12]\s*\d{2}\s*(?:0[1-9]|1[0-2]|[2-9]\d)\s*"
        r"(?:\d{2}|2[AB])\s*\d{3}\s*\d{3}(?:\s*\d{2})?"
    )
    _BRACKET_NAME_RE = re.compile(
        r"\[\s*([A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ][a-zéèêëàâäîïôöùûüç'\-]+"
        r"(?:[\s_]+[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]"
        r"[A-Za-zÉÈÊËÀÂÄÎÏÔÖÙÛÜÇéèêëàâäîïôöùûüç'\-]*){1,3})\s*\]"
    )

    def __init__(self, ini_path: str = "") -> None:
        """Charge les règles de contacts et alias du dossier actif."""
        self.ini_path: str = ini_path
        self._identity_rules: List[Tuple[re.Pattern[str], str]] = []
        self._coord_map: Dict[str, str] = {}
        self._load_workspace_rules()

    def _collect_rule_files(self) -> List[str]:
        """Liste les fichiers de règles du workspace pour l'indexation."""
        if not self.ini_path or not os.path.isfile(self.ini_path):
            return []
        cfg = PipelineConfig(self.ini_path)
        return [
            cfg.manual_contacts_file,
            cfg.contacts_file,
            cfg.discovered_contacts_file,
            cfg.discovered_chats_file,
        ]

    def _load_workspace_rules(self) -> None:
        """Compile les motifs des noms et coordonnées connus du dossier."""
        raw_names: Dict[str, str] = {}
        for rpath in self._collect_rule_files():
            if not rpath or not os.path.isfile(rpath):
                continue
            try:
                with open(rpath, "r", encoding="utf-8", errors="ignore") as f_in:
                    for raw_ln in f_in:
                        ln: str = raw_ln.strip()
                        if not ln or ln.startswith("#") or "=" not in ln:
                            continue
                        left_p, right_p = ln.split("=", 1)
                        target, alias, norm_id = DocumentTextUtils.resolve_contact_pair(
                            left_p, right_p
                        )
                        if not target or not alias or target.lower() == alias.lower():
                            continue
                        if DocumentTextUtils.is_contact_identifier(target):
                            if norm_id:
                                self._coord_map[norm_id] = alias
                        elif len(target) >= 3:
                            raw_names[target] = alias
            except OSError:
                continue
        for name_k in sorted(raw_names.keys(), key=lambda s: (-len(s), s.lower())):
            pat = re.compile(re.escape(name_k), re.IGNORECASE)
            self._identity_rules.append((pat, raw_names[name_k]))

    @staticmethod
    def _replace_isolated_match(text: str, pat: re.Pattern[str], alias: str) -> str:
        """
        Remplace une correspondance uniquement si elle n'est pas collée à des
        lettres/chiffres.
        """

        def _sub(match: re.Match[str]) -> str:
            """Vérifie les bornes alphanumériques autour de la correspondance."""
            s_idx, e_idx = match.span()
            if s_idx > 0 and text[s_idx - 1].isalnum():
                return match.group(0)
            if e_idx < len(text) and text[e_idx].isalnum():
                return match.group(0)
            return alias

        return pat.sub(_sub, text)

    @staticmethod
    def _mask_bracket_match(match: re.Match[str]) -> str:
        """Abrège une identité détectée entre crochets."""
        tokens: List[str] = [t for t in re.split(r"[\s_]+", match.group(1)) if t]
        first_tok: str = next(iter(tokens), "")
        last_init: str = tokens[-1][:1].upper() if tokens else ""
        return f"[{first_tok} {last_init}.]"

    def sanitize_line(self, line: str) -> str:
        """Retourne la ligne débarrassée des identités, e-mails, téléphones et NIR."""
        if not line:
            return line
        res: str = line
        for pat, alias in self._identity_rules:
            res = self._replace_isolated_match(res, pat, alias)
        res = self._BRACKET_NAME_RE.sub(self._mask_bracket_match, res)
        res = self._EMAIL_RE.sub(
            lambda m: self._coord_map.get(
                DocumentTextUtils.normalize_identifier(m.group(0)), "[EMAIL_MASQUE]"
            ),
            res,
        )
        res = DocumentTextUtils.REGEX_PHONE.sub(
            lambda m: self._coord_map.get(
                DocumentTextUtils.normalize_any_phone(m.group(0)), "[TEL_MASQUE]"
            ),
            res,
        )
        res = self._replace_isolated_match(res, self._SSN_RE, "[NIR_MASQUE]")
        return self._replace_isolated_match(res, self._IBAN_RE, "[IBAN_MASQUE]")
