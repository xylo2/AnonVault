# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Aides de formatage des contacts et pont vers desktop_app_kit.TreeviewTableHelper."""

from typing import List, Tuple
from doc_anonymizer.contact_csv_importer import normalize_phone_identifier
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path
from document_extractor.exchange_address_decoder import is_exchange_technical_address

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.table_helpers import (  # noqa: E402
    TreeviewTableHelper as _KitTreeviewTableHelper,
)
from desktop_app_kit.theme import checkbox_col_width  # noqa: E402


class TreeviewTableHelper(_KitTreeviewTableHelper):
    """Étend TreeviewTableHelper avec le formatage métier des contacts."""

    @staticmethod
    def get_checkbox_column_width() -> int:
        """Retourne la largeur harmonisée de la colonne case à cocher (#0)."""
        return checkbox_col_width()

    @staticmethod
    def format_phone_display(raw_phone: str) -> str:
        """
        Formate un numéro FR en paires lisibles (ex: 0612345678 -> 06 12 34 56 78).
        """
        norm: str = normalize_phone_identifier(raw_phone)
        if len(norm) == 10 and norm.startswith("0") and norm.isdigit():
            return " ".join(norm[i : i + 2] for i in range(0, 10, 2))
        return norm

    @staticmethod
    def extract_contact_domains(identifiers: List[str]) -> List[str]:
        """Extrait la liste ordonnée et dédoublonnée des domaines e-mail."""
        domains: List[str] = []
        seen: set[str] = set()
        for raw_id in identifiers:
            clean_id: str = str(raw_id).lstrip("* ").strip().lower()
            if "@" in clean_id and not is_exchange_technical_address(clean_id):
                _, dom_raw = clean_id.split("@", 1)
                dom: str = dom_raw.strip()
                if dom and dom not in seen:
                    seen.add(dom)
                    domains.append(dom)
        return domains

    @classmethod
    def split_contact_identifiers(cls, identifiers: List[str]) -> Tuple[str, str]:
        """Sépare proprement numéros de téléphone et adresses e-mail sans doublon."""
        phones: List[str] = []
        emails: List[str] = []
        seen_norms: set[str] = set()
        for raw_id in identifiers:
            clean_id: str = str(raw_id).lstrip("* ").strip()
            if not clean_id:
                continue
            if "@" in clean_id:
                low_m: str = clean_id.lower()
                if is_exchange_technical_address(low_m):
                    continue
                if low_m not in seen_norms:
                    seen_norms.add(low_m)
                    emails.append(clean_id)
            else:
                norm_p: str = normalize_phone_identifier(clean_id)
                if not norm_p or not any(ch.isdigit() for ch in norm_p):
                    continue
                if norm_p not in seen_norms:
                    seen_norms.add(norm_p)
                    phones.append(cls.format_phone_display(norm_p))
        return "  •  ".join(phones), "  •  ".join(emails)
