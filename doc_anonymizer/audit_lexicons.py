# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont vers text_anonymizer.lexicons.AuditLexicons via sibling_bootstrap."""

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")

from text_anonymizer.lexicons import AuditLexicons  # noqa: E402

__all__ = ["AuditLexicons"]
