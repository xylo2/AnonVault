# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Façade d'exportation facultative du carnet de contacts nettoyé via ContactsNormalizer."""

import os
import sys
from typing import Any, Dict, List, Set, Tuple


def _import_clean_exporter_classes() -> Tuple[Any, Any]:
    """Importe ContactsConfig et CleanContactsExporter depuis contact_normalizer."""
    try:
        from contact_normalizer.clean_exporter import CleanContactsExporter
        from contact_normalizer.config_manager import ContactsConfig
        return ContactsConfig, CleanContactsExporter
    except ImportError:
        root_d: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sib_src: str = os.path.join(os.path.dirname(root_d), "ContactsNormalizer", "src")
        if os.path.isdir(sib_src) and sib_src not in sys.path:
            sys.path.insert(0, sib_src)
        from contact_normalizer.clean_exporter import CleanContactsExporter
        from contact_normalizer.config_manager import ContactsConfig
        return ContactsConfig, CleanContactsExporter


class CleanContactsRosterExporter:
    """Délègue à CleanContactsExporter l'export des fiches filtrées par statut et format."""

    FORMAT_GOOGLE_CSV: str = "CSV Google Contacts (.csv) — Gmail / Android"
    FORMAT_VCARD: str = "vCard 3.0 (.vcf) — Apple iPhone / Mac / Thunderbird"
    FORMAT_OUTLOOK_CSV: str = "CSV Outlook / Excel (.csv) — Point-virgule UTF-8"

    ALL_FORMATS: List[str] = [
        FORMAT_GOOGLE_CSV,
        FORMAT_VCARD,
        FORMAT_OUTLOOK_CSV,
    ]

    SCOPE_BOTH: str = "both"
    SCOPE_KEEP_ONLY: str = "keep"
    SCOPE_UNDECIDED_ONLY: str = "undecided"

    SCOPE_OPTIONS: List[Tuple[str, str]] = [
        ('Les contacts "Gardés" et "À trier" (tous les non-ignorés)', SCOPE_BOTH),
        ('Uniquement les contacts marqués "Garder"', SCOPE_KEEP_ONLY),
        ('Uniquement les contacts encore "À trier"', SCOPE_UNDECIDED_ONLY),
    ]

    @classmethod
    def allowed_decisions_for_scope(cls, scope: str) -> Set[str]:
        """Retourne l'ensemble des statuts autorisés pour un périmètre donné."""
        if scope == cls.SCOPE_KEEP_ONLY:
            return {"keep"}
        if scope == cls.SCOPE_UNDECIDED_ONLY:
            return {"undecided"}
        return {"keep", "undecided"}

    @classmethod
    def count_exportable_contacts(cls, items: List[Dict[str, Any]], scope: str = SCOPE_BOTH) -> int:
        """Compte le nombre de fiches non vides correspondant au périmètre choisi."""
        allowed: Set[str] = cls.allowed_decisions_for_scope(scope)
        total: int = 0
        for it in items:
            dec: str = str(it.get("decision") or ("keep" if it.get("selected", True) else "ignore"))
            if dec in allowed and str(it.get("display_name") or "").strip():
                total += 1
        return total

    @classmethod
    def export_to_file(
        cls,
        ini_path: str,
        items: List[Dict[str, Any]],
        output_path: str,
        format_label: str,
        scope: str = SCOPE_BOTH,
    ) -> int:
        """Exporte les fiches filtrées vers output_path via CleanContactsExporter."""
        ContactsConfig, CleanContactsExporter = _import_clean_exporter_classes()
        cfg = ContactsConfig(ini_path)
        exporter = CleanContactsExporter(config=cfg)
        records = exporter.normalize_ui_items_to_records(
            items, allowed_decisions=cls.allowed_decisions_for_scope(scope)
        )
        fmt_code: str = (
            "vcard"
            if format_label == cls.FORMAT_VCARD
            else ("outlook_csv" if format_label == cls.FORMAT_OUTLOOK_CSV else "google_csv")
        )
        return exporter.export_records(records, output_path, fmt=fmt_code)
