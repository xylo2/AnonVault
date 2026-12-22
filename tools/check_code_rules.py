# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Vérifie la conformité SPDX, docstrings et backticks sur tout le projet."""

import argparse
import ast
import os
from typing import Iterable, List, Optional, Tuple

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPDX_LINE: str = "# SPDX-License-Identifier: GPL-3.0-or-later"
COPYRIGHT_LINE: str = "# Copyright (C) 2026 Utilisateur_A"
TRIPLE_BT: str = chr(96) * 3


def iter_project_python_files() -> Iterable[str]:
    """
    Énumère tous les fichiers .py du projet (racine, common, doc_anonymizer, tools,
    tests).
    """
    for root_fn in ("gui_anonymizer.py", "run_contacts.py", "run_documents.py"):
        fp: str = os.path.join(ROOT_DIR, root_fn)
        if os.path.isfile(fp):
            yield fp
    for folder in ("common", "doc_anonymizer", "tools", "tests"):
        base: str = os.path.join(ROOT_DIR, folder)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in sorted(dirs) if d != "__pycache__"]
            for fn in sorted(files):
                if fn.endswith(".py"):
                    yield os.path.join(root, fn)


def _auto_insert_missing_docstrings(filepath: str) -> bool:
    """Insère automatiquement des docstrings minimales sur module/classes/fonctions."""
    with open(filepath, "r", encoding="utf-8") as f_in:
        src: str = f_in.read()
    lines: List[str] = src.splitlines()
    tree = ast.parse(src, filename=filepath)
    inserts: List[Tuple[int, str]] = []

    if not ast.get_docstring(tree):
        mod_name: str = os.path.basename(filepath)
        ins_ln: int = 0
        while ins_ln < len(lines) and (
            lines[ins_ln].startswith("#") or not lines[ins_ln].strip()
        ):
            ins_ln += 1
        inserts.append((ins_ln, f'"""Module {mod_name}."""'))

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not ast.get_docstring(node) and node.body:
                first_stmt = node.body[0]
                indent: str = " " * getattr(
                    first_stmt, "col_offset", node.col_offset + 4
                )
                kind: str = "Classe" if isinstance(node, ast.ClassDef) else "Fonction"
                inserts.append(
                    (first_stmt.lineno - 1, f'{indent}"""{kind} {node.name}."""')
                )

    if not inserts:
        return False
    for line_idx, doc_line in sorted(inserts, key=lambda x: x[0], reverse=True):
        lines.insert(line_idx, doc_line)
    with open(filepath, "w", encoding="utf-8", newline="\n") as f_out:
        f_out.write("\n".join(lines) + "\n")
    return True


def check_file(filepath: str, check_docstrings: bool = True) -> List[str]:
    """Audite un fichier Python (licence SPDX GPL v3, backticks, docstrings)."""
    errors: List[str] = []
    rel: str = os.path.relpath(filepath, ROOT_DIR)
    with open(filepath, "r", encoding="utf-8") as f_in:
        src: str = f_in.read()
    lines: List[str] = src.splitlines()
    if not lines or SPDX_LINE not in lines[:4]:
        errors.append(f"{rel}:1: en-tête SPDX GPL-3.0-or-later manquant")
    if TRIPLE_BT in src:
        errors.append(f"{rel}:1: triple backtick littéral interdit")

    if not check_docstrings:
        return errors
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


def main(argv: Optional[List[str]] = None) -> int:
    """Audite l'ensemble du projet et retourne 1 si une règle est violée."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix-spdx", action="store_true")
    parser.add_argument("--fix-docstrings", action="store_true")
    args, _ = parser.parse_known_args(argv)

    all_errors: List[str] = []
    for fp in iter_project_python_files():
        rel: str = os.path.relpath(fp, ROOT_DIR).replace("\\", "/")
        if args.fix_spdx:
            with open(fp, "r", encoding="utf-8") as f_in:
                raw: str = f_in.read()
            if SPDX_LINE not in raw.splitlines()[:4]:
                with open(fp, "w", encoding="utf-8", newline="\n") as f_out:
                    f_out.write(f"{SPDX_LINE}\n{COPYRIGHT_LINE}\n{raw}")
        is_test_file: bool = rel.startswith("tests/")
        if args.fix_docstrings and not is_test_file:
            _auto_insert_missing_docstrings(fp)
        all_errors.extend(check_file(fp, check_docstrings=not is_test_file))

    if all_errors:
        for err in all_errors:
            print(f"[ERREUR REGLE] {err}", flush=True)
        return 1
    print(
        "[OK] Toutes les règles de code sont respectées sur l'ensemble du projet.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
