# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""
Package regroupant les tests unitaires et d'intégration du projet.
"""
import os
import sys

_TESTS_DIR: str = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR: str = os.path.dirname(_TESTS_DIR)
_SIBLING_CONTACTS: str = os.path.join(
    os.path.dirname(_ROOT_DIR), "ContactsNormalizer", "src"
)
if os.path.isdir(_SIBLING_CONTACTS) and _SIBLING_CONTACTS not in sys.path:
    sys.path.insert(0, _SIBLING_CONTACTS)
