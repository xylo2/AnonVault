# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Délégation de la fusion et défusion manuelle vers ContactsNormalizer."""

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("ContactsNormalizer")

from contact_normalizer.contact_grouping_service import (  # noqa: E402, F401
    ContactGroupingService,
)

__all__ = ["ContactGroupingService"]
