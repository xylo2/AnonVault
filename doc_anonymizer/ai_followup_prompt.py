# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Générateur de requête IA de suivi anonymisée à l'étape 9."""

import os
import re
from typing import Dict, List


class AiFollowupPromptBuilder:
    """Construit une requête de relance prête à copier depuis un retour IA."""

    _QUESTION_RE = re.compile(
        r"^[^\r\n]{8,220}\?$",
        re.MULTILINE,
    )
    _MISSING_HINT_RE = re.compile(
        r"(?:pi[eè]ce|document|justificatif|annexe|manquant|compl[eé]ment|"
        r"pr[eé]cision|chronologie|bulletin|attestation|certificat|courrier)",
        re.IGNORECASE,
    )

    @classmethod
    def extract_ai_requests(cls, raw_ai_text: str, max_items: int = 8) -> List[str]:
        """Extrait les questions et demandes de pièces complémentaires de l'IA."""
        if not raw_ai_text or not raw_ai_text.strip():
            return []
        extracted: List[str] = []
        seen: set[str] = set()
        for raw_ln in raw_ai_text.splitlines():
            clean: str = re.sub(r"^[\s\-\*\•\d\.\)]+", "", raw_ln).strip()
            if len(clean) < 10 or len(clean) > 220:
                continue
            is_q: bool = clean.endswith("?")
            has_hint: bool = bool(cls._MISSING_HINT_RE.search(clean))
            if not (is_q or has_hint):
                continue
            low_k: str = clean.lower()
            if low_k not in seen:
                seen.add(low_k)
                extracted.append(clean)
            if len(extracted) >= max_items:
                break
        return extracted

    @classmethod
    def build_followup_prompt(
        cls,
        raw_ai_text: str,
        new_batch_files: List[str] | None = None,
        extra_notes: str = "",
    ) -> str:
        """Génère le texte complet de la requête de suivi anonymisée."""
        requests: List[str] = cls.extract_ai_requests(raw_ai_text)
        lines: List[str] = [
            "Suite à ta première analyse des pièces anonymisées du dossier, "
            "voici les éléments complémentaires demandés :\n",
        ]
        if requests:
            lines.append("1) Points et pièces demandés dans ta réponse précédente :")
            for req in requests:
                lines.append(f"   - {req}")
            lines.append("")
        files_list: List[str] = [
            os.path.basename(p) for p in (new_batch_files or []) if str(p).strip()
        ]
        if files_list:
            lines.append("2) Nouveaux lots anonymisés joints à cette relance :")
            for fn in files_list[:15]:
                lines.append(f"   - {fn}")
            lines.append("")
        clean_notes: str = (extra_notes or "").strip()
        if clean_notes:
            lines.append("3) Précisions factuelles complémentaires :")
            lines.append(f"   {clean_notes}\n")
        lines.extend(
            [
                "Consignes impératives pour ta réponse :",
                (
                    "- Intègre ces nouveaux éléments à ta synthèse et à la frise"
                    " chronologique."
                ),  # fmt: skip
                (
                    "- Conserve strictement tous les alias anonymisés existants (sans"
                    " tenter de deviner les vrais noms)."
                ),  # fmt: skip
                (
                    "- Cite systématiquement les références exactes des fichiers"
                    " sources (# SOURCE TRANSCRIPTION : ...)."
                ),  # fmt: skip
            ]
        )
        return "\n".join(lines).strip() + "\n"

    @classmethod
    def list_recent_batch_files(cls, results_dir: str, limit: int = 10) -> List[str]:
        """
        Liste les fichiers de lots anonymisés récents disponibles dans results_dir.
        """
        if not results_dir or not os.path.isdir(results_dir):
            return []
        found: List[str] = []
        for root_p, _, files in os.walk(results_dir):
            for fn in sorted(files):
                if fn.lower().endswith(".txt") and not fn.startswith("."):
                    found.append(os.path.join(root_p, fn))
        return found[-limit:]
