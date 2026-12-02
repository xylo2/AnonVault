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
    """Délègue à CleanContactsExporter l'export des fiches filtrées par statut, source et format."""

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

    SOURCE_ALL: str = "all"
    SOURCE_CATALOG_ONLY: str = "catalog"
    SOURCE_DISCOVERED_ONLY: str = "discovered"

    SOURCE_OPTIONS: List[Tuple[str, str]] = [
        ("Tous les contacts retenus (carnets initiaux + découverts)", SOURCE_ALL),
        ("Carnets initiaux uniquement (.csv / .vcf)", SOURCE_CATALOG_ONLY),
        ("Contacts découverts uniquement (e-mails, chats, audit)", SOURCE_DISCOVERED_ONLY),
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
    def filter_items_for_export(
        cls,
        items: List[Dict[str, Any]],
        scope: str = SCOPE_BOTH,
        source_filter: str = SOURCE_ALL,
    ) -> List[Dict[str, Any]]:
        """Filtre les fiches par statut et origine (carnets initiaux vs découverts)."""
        allowed: Set[str] = cls.allowed_decisions_for_scope(scope)
        filtered: List[Dict[str, Any]] = []
        for it in items:
            dec: str = str(it.get("decision") or ("keep" if it.get("selected", True) else "ignore"))
            if dec not in allowed or not str(it.get("display_name") or "").strip():
                continue
            is_disc: bool = bool(it.get("is_discovered")) or str(it.get("source_origin") or "Carnet") != "Carnet"
            if source_filter == cls.SOURCE_CATALOG_ONLY and is_disc:
                continue
            if source_filter == cls.SOURCE_DISCOVERED_ONLY and not is_disc:
                continue
            filtered.append(it)
        return filtered

    @classmethod
    def count_exportable_contacts(
        cls,
        items: List[Dict[str, Any]],
        scope: str = SCOPE_BOTH,
        source_filter: str = SOURCE_ALL,
    ) -> int:
        """Compte le nombre de fiches non vides correspondant aux critères choisis."""
        return len(cls.filter_items_for_export(items, scope=scope, source_filter=source_filter))

    @classmethod
    def export_to_file(
        cls,
        ini_path: str,
        items: List[Dict[str, Any]],
        output_path: str,
        format_label: str,
        scope: str = SCOPE_BOTH,
        source_filter: str = SOURCE_ALL,
    ) -> int:
        """Exporte les fiches filtrées vers output_path via CleanContactsExporter."""
        ContactsConfig, CleanContactsExporter = _import_clean_exporter_classes()
        cfg = ContactsConfig(ini_path)
        exporter = CleanContactsExporter(config=cfg)
        matching_items = cls.filter_items_for_export(
            items, scope=scope, source_filter=source_filter
        )
        records = exporter.normalize_ui_items_to_records(
            matching_items, allowed_decisions=cls.allowed_decisions_for_scope(scope)
        )
        fmt_code: str = (
            "vcard"
            if format_label == cls.FORMAT_VCARD
            else ("outlook_csv" if format_label == cls.FORMAT_OUTLOOK_CSV else "google_csv")
        )
        return exporter.export_records(records, output_path, fmt=fmt_code)
