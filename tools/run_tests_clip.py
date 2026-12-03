# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Lanceur de tests d'AnonVault déléguant à tests_runner."""

import os
import re
import subprocess
import sys
from typing import Any, List, Optional, Tuple

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT_DIR: str = os.path.dirname(ROOT_DIR)
VENV_DIR: str = os.path.join(ROOT_DIR, ".venv")
VENV_PY: str = os.path.join(
    VENV_DIR,
    "Scripts" if os.name == "nt" else "bin",
    "python.exe" if os.name == "nt" else "python",
)
SIBLINGS = (
    "TestsRunner",
    "TextAnonymizer",
    "DocumentExtractor",
    "ContactsNormalizer",
    "AudioTranscriber",
)


def _export_pythonpath() -> None:
    """Propage les dossiers src des dépôts frères locaux via PYTHONPATH."""
    local_paths = [
        os.path.join(PARENT_DIR, s, "src")
        for s in SIBLINGS
        if os.path.isdir(os.path.join(PARENT_DIR, s, "src"))
    ]
    for lp in reversed(local_paths):
        if lp not in sys.path:
            sys.path.insert(0, lp)
    existing = os.environ.get("PYTHONPATH", "")
    parts = [p for p in local_paths if p not in existing.split(os.pathsep)]
    if existing:
        parts.append(existing)
    os.environ["PYTHONPATH"] = os.pathsep.join(parts)
_export_pythonpath()

if os.path.isfile(VENV_PY) and os.path.normcase(
    os.path.abspath(sys.executable)
) != os.path.normcase(os.path.abspath(VENV_PY)):
    cmd_v = [VENV_PY, os.path.abspath(__file__), *sys.argv[1:]]
    sys.exit(subprocess.run(cmd_v, cwd=ROOT_DIR, check=False).returncode)

from tests_runner import parse_failed_tests_arg, run_cli  # noqa: E402


def _extract_test_id(label: str) -> str:
    """Extrait 'pkg.mod.Class.method' depuis 'method (pkg.mod.Class)'."""
    clean: str = next(iter(label.strip().split(" (timeout", 1)), "").strip()
    match = re.match(r"^([^\s(]+)\s*\(([^)]+)\)", clean)
    cand: str = f"{match.group(2).strip()}.{match.group(1).strip()}" if match else clean
    if cand.startswith("unittest."):
        return ""
    return cand if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", cand) else ""


def _parse_failed(raw_cli: str) -> List[str]:
    """Parse la liste des tests KO depuis --failed-tests ou l'environnement."""
    items = parse_failed_tests_arg(raw_cli)
    return [t for item in items if (t := _extract_test_id(item))]


def compact_error_report(raw_output: str) -> str:
    """Compacte une sortie unittest en conservant tracebacks et warnings."""
    out: List[str] = []
    for raw_ln in raw_output.splitlines():
        cur: str = raw_ln.strip()
        is_err = cur.startswith(("FAIL:", "ERROR:")) or "Warning:" in cur
        if is_err or cur.startswith(("Ran ", "OK", "FAILED")):
            out.append(cur)
    return "\n".join(out)
def extract_coverage_section(raw_output: str) -> str:
    """Extrait le bilan de couverture et les modules incomplets (< 100 %)."""
    lines: List[str] = []
    for ln in raw_output.splitlines():
        s: str = ln.strip()
        if "COUVERTURE GLOBALE" in s:
            match = re.search(r"([0-9]+(?:\.[0-9]+)?)%", s)
            if match:
                lines.append(f"COUVERTURE GLOBALE : {float(match.group(1)):.1f}%")
        elif "|" in s and "%" in s and "100.0%" not in s:
            lines.append(s)
    return "\n".join(lines)


def format_coverage_details(cov: Any, total_tests: int) -> Tuple[float, List[str]]:
    """Calcule la couverture globale depuis un objet coverage.Coverage."""
    pct: float = float(cov.report())
    return pct, [f"COUVERTURE GLOBALE : {pct:.1f}% ({total_tests} tests unitaires)"]


def main(argv: Optional[List[str]] = None) -> int:
    """Exécute le lanceur de tests unifié sur la racine d'AnonVault."""
    raw_argv: List[str] = list(sys.argv[1:] if argv is None else argv)
    cleaned: List[str] = []
    idx: int = 0
    while idx < len(raw_argv):
        if raw_argv[idx] == "--module" and idx + 1 < len(raw_argv):
            cleaned.extend(["--failed-tests", raw_argv[idx + 1]])
            idx += 2
        else:
            cleaned.append(raw_argv[idx])
            idx += 1
    if "--no-clipboard" not in cleaned:
        cleaned.append("--no-clipboard")
    return run_cli(project_root=ROOT_DIR, argv=cleaned)


if __name__ == "__main__":
    sys.exit(main())
