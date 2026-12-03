# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont vers text_anonymizer.residual_scanner (venv ou ../TextAnonymizer)."""

import os
import sys

try:
    from text_anonymizer.residual_scanner import ResidualNameScanner
except ImportError:
    _ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _cand in (
        os.path.join(os.path.dirname(_ROOT), "TextAnonymizer"),
        os.path.join(os.path.dirname(_ROOT), "TextAnonymizer", "src"),
    ):
        if os.path.isdir(_cand) and _cand not in sys.path:
            sys.path.insert(0, _cand)
    from text_anonymizer.residual_scanner import ResidualNameScanner

__all__ = ["ResidualNameScanner"]
