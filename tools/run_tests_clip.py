# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Exécute les règles de code, les tests parallèles et le contrôle de couverture."""

import argparse
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
import re
import sys
import tempfile
import time
from typing import Any, List, Optional, Set, Tuple
import unittest
import warnings

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
sys.modules.setdefault("tools.run_tests_clip", sys.modules[__name__])

HEAVY_MODULES: Tuple[str, ...] = (
    "tests.test_gui_app",
    "tests.test_todo_workflow_improvements",
    "tests.test_prewarm_step1_cache",
    "tests.test_detected_bugs_fixes",
    "tests.test_tree_column_customization",
    "tests.test_gui_ergonomics",
    "tests.test_app_icon_generator",
)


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
    raw: str = (raw_cli or os.environ.get("WATCH_CLIPBOARD_FAILED_TESTS", "")).strip()
    if not raw:
        return []
    if raw.startswith("["):
        try:
            data = json.loads(raw)
            if isinstance(data, list):
                return [t for x in data if (t := _extract_test_id(str(x)))]
        except json.JSONDecodeError:
            pass
    return [t for p in raw.split("|") if (t := _extract_test_id(p))]
def _build_cov(data_file: Optional[str] = None) -> Optional[Any]:
    """Construit l'instance coverage.Coverage en lisant pyproject.toml."""
    try:
        import coverage  # type: ignore[import-not-found]
    except ImportError:
        return None
    cfg_p: str = os.path.join(ROOT_DIR, "pyproject.toml")
    kw: dict[str, Any] = {
        "config_file": cfg_p if os.path.isfile(cfg_p) else False,
        "source": [os.path.join(ROOT_DIR, d) for d in ("common", "doc_anonymizer", "tools")],
        "omit": ["*/__init__.py", "*/tests/*", "*/.venv/*", "*/venv/*"],
    }
    if data_file:
        kw["data_file"] = data_file
    return coverage.Coverage(**kw)


def _run_target_worker(tgt: str, cov_dir: Optional[str]) -> Tuple[str, bool, int, float, str, Optional[str]]:
    """Exécute une cible unittest en silence avec accélération UI native."""
    tm: float = time.perf_counter()
    if "test_app_icon" not in tgt:
        os.environ["ANONYMIZER_SCREEN_READER"] = "1"
    safe_name: str = re.sub(r"[^A-Za-z0-9_]+", "_", tgt)
    cov_file: Optional[str] = os.path.join(cov_dir, f".cov_{safe_name}_{os.getpid()}") if cov_dir else None
    cov = _build_cov(data_file=cov_file) if cov_file else None
    if cov is not None:
        cov.start()
    stream, noise = io.StringIO(), io.StringIO()
    with redirect_stdout(noise), redirect_stderr(noise), warnings.catch_warnings(record=True) as cw:
        warnings.simplefilter("default")
        res = unittest.TextTestRunner(stream=stream, verbosity=2).run(unittest.TestLoader().loadTestsFromName(tgt))
    if cov is not None:
        cov.stop()
        cov.save()
    out_s: str = stream.getvalue() + "".join(f"\n{w.filename}:{w.lineno}: {w.category.__name__}: {w.message}" for w in cw)
    return tgt, (res.wasSuccessful() and not cw), res.testsRun, time.perf_counter() - tm, out_s, cov_file
def compact_error_report(raw_output: str) -> str:
    """Compacte une sortie unittest en conservant le traceback et l'assertion exacte."""
    out: List[str] = []
    warns: List[str] = []
    seen: Set[str] = set()
    ran_ln = st_ln = ""
    lines = raw_output.splitlines()
    i = 0
    while i < len(lines):
        cur = lines[i].strip()
        m_hdr = re.match(r"^(FAIL|ERROR):\s+(.+)$", cur)
        if m_hdr:
            kind, tname = m_hdr.group(1), m_hdr.group(2).strip()
            blk: List[str] = []
            seen_tb: bool = False
            i += 1
            while i < len(lines):
                raw_l = lines[i].strip()
                if raw_l.startswith("Traceback (most recent call last)"):
                    seen_tb = True
                if re.match(r"^-{10,}$", raw_l) and not seen_tb:
                    i += 1
                    continue
                if re.match(r"^(={10,}|-{10,}|Ran \d+ test)", raw_l):
                    break
                if raw_l:
                    blk.append(raw_l)
                i += 1
            tail: List[str] = blk[-5:] if blk else ["(aucun traceback)"]
            msg: str = tail[-1]
            sig: str = f"{kind}:{msg}"
            if sig in seen:
                out.append(f"[DOUBLON] {kind}: {tname} -> {msg}")
            else:
                out.append(f"{kind}: {tname}")
                out.extend(f"  {ln}" for ln in tail)
                seen.add(sig)
            continue
        if re.search(r"\b\w*Warning:", cur) and cur not in seen:
            seen.add(cur)
            warns.append(f"WARNING: {cur}")
        elif re.match(r"^Ran \d+ tests? in .+$", cur):
            ran_ln = cur
        elif re.match(r"^(OK|FAILED).*$", cur):
            st_ln = cur
        i += 1
    if warns:
        out.extend(["WARNINGS DÉTECTÉS :", *warns])
    if ran_ln:
        out.append(f"{ran_ln} | {st_ln}" if st_ln else ran_ln)
    return "\n".join(out)
def format_coverage_details(cov: Any, total_tests: int) -> Tuple[float, List[str]]:
    """Calcule la couverture globale et liste les modules en dessous de 85 %."""
    buf = io.StringIO()
    pct: float = float(cov.report(file=buf, skip_empty=True, show_missing=True))
    low_modules: List[str] = []
    for raw_ln in buf.getvalue().splitlines():
        parts = raw_ln.split()
        first_col: str = next(iter(parts), "")
        if len(parts) < 4 or first_col in {"Name", "TOTAL"} or raw_ln.startswith("-"):
            continue
        pct_idx: int = next((idx for idx, tok in enumerate(parts) if tok.endswith("%")), -1)
        if pct_idx >= 3:
            try:
                mod_pct: float = float(parts[pct_idx].rstrip("%"))
                if mod_pct < 85.0:
                    mod_p: str = os.path.relpath(" ".join(parts[: pct_idx - 2]), ROOT_DIR).replace("\\", "/")
                    low_modules.append(f"  - {mod_p} : {mod_pct:.1f}%")
            except ValueError:
                pass
    summary: List[str] = [f"COUVERTURE GLOBALE : {pct:.1f}% ({total_tests} tests unitaires)"]
    if low_modules:
        summary.extend(["Modules < 85.0% :", *low_modules])
    return pct, summary


def extract_coverage_section(raw_output: str) -> str:
    """Extrait le bilan de couverture et les modules incomplets (< 100 %)."""
    lines: List[str] = []
    for ln in raw_output.splitlines():
        s: str = ln.strip()
        if "COUVERTURE GLOBALE" in s and (m := re.search(r"([0-9]+(?:\.[0-9]+)?)%", s)):
            lines.append(f"COUVERTURE GLOBALE : {float(m.group(1)):.1f}%")
        elif "|" in s and "%" in s and "100.0%" not in s:
            lines.append(s)
    return "\n".join(lines)


def _auto_fix_urls_and_svg() -> None:
    """Répare automatiquement les URLs, namespaces SVG et nettoie les temporaires."""
    from tools.fix_docs_and_svg_urls import cleanup_temp_files, fix_chat_domain_in_python, fix_markdown_docs, fix_svg_namespace
    fixed = fix_svg_namespace(ROOT_DIR) + fix_chat_domain_in_python(ROOT_DIR) + fix_markdown_docs(ROOT_DIR)
    cleanup_temp_files(ROOT_DIR)
    if fixed:
        print(f"[AUTO-FIX URLs] Réparé : {', '.join(fixed)}", flush=True)


def _check_code_rules() -> int:
    """Vérifie la conformité SPDX et docstrings avant d'exécuter les tests."""
    from tools.check_code_rules import main as check_rules_main
    return check_rules_main()


def main(argv: Optional[List[str]] = None) -> int:
    """Exécute les vérifications de règles, tests parallèles et seuil de couverture."""
    warnings.simplefilter("default")
    _auto_fix_urls_and_svg()
    if _check_code_rules() != 0:
        if argv is None:
            os._exit(1)
        return 1
    p = argparse.ArgumentParser()
    p.add_argument("--pattern", default="test_*.py")
    p.add_argument("--module", default="")
    p.add_argument("--failed-tests", default="")
    p.add_argument("--report-file", default="")
    p.add_argument("--coverage-file", default="")
    p.add_argument("--min-coverage", type=float, default=85.0)
    args, _ = p.parse_known_args(argv)
    t0: float = time.perf_counter()
    failed: List[str] = _parse_failed(args.failed_tests)
    tdir: str = os.path.join(ROOT_DIR, "tests")
    mods: List[str] = sorted(
        (f"tests.{f[:-3]}" for f in os.listdir(tdir) if f.startswith("test_") and f.endswith(".py")),
        key=lambda m: (HEAVY_MODULES.index(m) if m in HEAVY_MODULES else len(HEAVY_MODULES), m),
    )
    targets: List[str] = failed or ([args.module] if args.module else mods)
    nb_targets: int = len(targets)
    workers: int = min(4, max(2, os.cpu_count() or 2), nb_targets)
    print(f"=== Tests parallèles ({nb_targets} cible(s), {workers} workers) ===", flush=True)
    total = done_i = 0
    chunks, cov_files = [], []
    with tempfile.TemporaryDirectory(prefix="cov_clip_") as cov_dir:
        full_run, use_cov = (not failed and not args.module), (cov_dir if not failed else None)
        pool = ProcessPoolExecutor(max_workers=workers)
        try:
            fut_to_tgt = {pool.submit(_run_target_worker, tgt, use_cov): tgt for tgt in targets}
            pending = set(fut_to_tgt.keys())
            last_p: float = time.perf_counter()
            while pending:
                finished, pending = wait(pending, timeout=2.0, return_when=FIRST_COMPLETED)
                now: float = time.perf_counter()
                if not finished:
                    if now - last_p > 35.0:
                        for f_st in pending:
                            done_i += 1
                            chunks.append(f"ERROR: {fut_to_tgt[f_st]} (timeout > 35s)\nTimeoutError: Blocage GUI")
                        break
                    print(f"  ... En cours ({done_i}/{nb_targets}) ({now - t0:.1f}s)", flush=True)
                    continue
                last_p = now
                for fut in finished:
                    done_i += 1
                    tgt, ok, cnt, dur, out_s, cf = fut.result()
                    total += cnt
                    chunks.append(out_s)
                    if cf and os.path.isfile(cf):
                        cov_files.append(cf)
                    print(f"  [{done_i:>2}/{nb_targets}] [{'OK' if ok else 'FAIL'}] {tgt} ({cnt} test(s), {dur:.2f}s)", flush=True)
        finally:
            for proc in getattr(pool, "_processes", {}).values():
                try:
                    proc.terminate()
                except Exception:
                    pass
            pool.shutdown(wait=False, cancel_futures=True)
        comp: str = compact_error_report("\n".join(chunks))
        err: bool = any(ln.startswith(("FAIL:", "ERROR:", "WARNINGS DÉTECTÉS")) for ln in comp.splitlines())
        clean: List[str] = [ln for ln in comp.splitlines() if not re.match(r"^(Ran \d+ tests? in .+|OK.*|FAILED.*)$", ln)]
        clean.append(f"Ran {total} tests in {time.perf_counter() - t0:.3f}s | {'FAILED' if err else 'OK'}")
        if use_cov and cov_files and (final_cov := _build_cov(data_file=os.path.join(cov_dir, ".cov_final"))) is not None:
            final_cov.combine(data_paths=cov_files)
            pct, cov_lines = format_coverage_details(final_cov, total)
            clean.extend(cov_lines)
            if args.coverage_file:
                os.makedirs(os.path.dirname(os.path.abspath(args.coverage_file)), exist_ok=True)
                with open(args.coverage_file, "w", encoding="utf-8") as f_cov:
                    f_cov.write("\n".join(cov_lines) + "\n")
            if full_run and args.min_coverage > 0.0 and pct < args.min_coverage:
                err = True
        rep: str = "\n".join(clean)
        print(f"\n=== Bilan ===\n{rep}", flush=True)
        if args.report_file:
            os.makedirs(os.path.dirname(os.path.abspath(args.report_file)), exist_ok=True)
            with open(args.report_file, "w", encoding="utf-8") as f_rep:
                f_rep.write(rep + "\n")
    sys.stdout.flush()
    if argv is None:
        os._exit(1 if err else 0)
    return 1 if err else 0


if __name__ == "__main__":
    raise SystemExit(main())
