# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Délégation du parsing CSV/vCard et des alias initiaux vers ContactsNormalizer."""

from typing import Any
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("ContactsNormalizer")

from contact_normalizer.catalog_parser import (  # noqa: E402, F401
    CONTACT_HEADER_HINTS,
    build_person_initial_alias,
    is_phone_or_email_col,
    normalize_phone_identifier,
    parse_catalog_file_to_mapping,
    record_mapping_entry,
)


def import_vcard_classes() -> tuple[Any, Any]:
    """Importe ContactsConfig et VCardContactsReader depuis contact_normalizer."""
    ensure_sibling_path("ContactsNormalizer")
    from contact_normalizer.config_manager import ContactsConfig
    from contact_normalizer.vcard_reader import VCardContactsReader

    return ContactsConfig, VCardContactsReader


__all__ = [
    "CONTACT_HEADER_HINTS",
    "build_person_initial_alias",
    "import_vcard_classes",
    "is_phone_or_email_col",
    "normalize_phone_identifier",
    "parse_catalog_file_to_mapping",
    "record_mapping_entry",
]
