# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Vérifie la conformité des fichiers Python aux règles de qualité du projet."""

import ast
import os
from typing import List

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def check_file(filepath: str) -> List[str]:
    """Audite un fichier Python (licence SPDX GPL v3 et docstrings)."""
    errors: List[str] = []
    rel: str = os.path.relpath(filepath, ROOT_DIR)
    with open(filepath, "r", encoding="utf-8") as f_in:
        src: str = f_in.read()
    lines: List[str] = src.splitlines()
    if not lines or "SPDX-License-Identifier: GPL-3.0-or-later" not in lines[0]:
        errors.append(f"{rel}:1: en-tête SPDX GPL-3.0-or-later manquant")

    tree = ast.parse(src, filename=rel)
    if not ast.get_docstring(tree):
        errors.append(f"{rel}:1: docstring de module manquante")

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not ast.get_docstring(node):
                errors.append(
                    f"{rel}:{node.lineno}: docstring manquante sur {node.name}"
                )
    return errors


def main() -> int:
    """Parcourt text_anonymizer/ et tools/ et échoue si une règle est violée."""
    all_errors: List[str] = []
    for folder in ("text_anonymizer", "tools"):
        base: str = os.path.join(ROOT_DIR, folder)
        for root, _, files in os.walk(base):
            for fn in sorted(files):
                if fn.endswith(".py"):
                    all_errors.extend(check_file(os.path.join(root, fn)))
    if all_errors:
        for err in all_errors:
            print(f"[ERREUR REGLE] {err}", flush=True)
        return 1
    print("[OK] Toutes les règles de code sont respectées.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
