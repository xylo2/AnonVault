# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Façade compatible vers desktop_app_kit.dropdown."""

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.dropdown import (  # noqa: E402, F401
    CleanDropdown,
    make_modern_dropdown,
)

__all__ = ["CleanDropdown", "make_modern_dropdown"]
