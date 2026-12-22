# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""
Délégation de l'enrichissement des contacts e-mail découverts vers ContactsNormalizer.
"""

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("ContactsNormalizer")

from contact_normalizer.discovered_contacts_builder import (  # noqa: E402, F401
    DiscoveredEmailContactsBuilder,
)

__all__ = ["DiscoveredEmailContactsBuilder"]
