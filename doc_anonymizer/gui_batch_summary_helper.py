# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Encart de bilan synthétique des lots produits en fin d'Étape 6."""

import json
import os
import tkinter as tk
from typing import Any, Dict
from desktop_app_kit import UI_COLORS, make_styled_button, register_scalable_font
from doc_anonymizer.batch_splitter import estimate_tokens
from doc_anonymizer.workspace_settings_store import WorkspaceSettingsManager


def build_batch_summary_panel(host: Any, card: tk.Frame) -> None:
    """Construit le panneau masqué de bilan des lots IA sur l'Étape 6."""
    host.batch_summary_frame = tk.Frame(
        card,
        bg="#eff6ff",
        highlightbackground="#93c5fd",
        highlightthickness=1,
        padx=12,
        pady=8,
    )
    top_row = tk.Frame(host.batch_summary_frame, bg="#eff6ff")
    top_row.pack(fill="x")
    host.batch_summary_var = tk.StringVar(value="")
    lbl_sum = tk.Label(
        top_row,
        textvariable=host.batch_summary_var,
        bg="#eff6ff",
        fg="#1e3a8a",
        font=("Segoe UI", 9, "bold"),
        justify="left",
    )
    lbl_sum.pack(side="left", fill="x", expand=True)
    register_scalable_font(lbl_sum, "Segoe UI", 9, "bold")
    make_styled_button(
        top_row,
        text="Ouvrir le dossier des lots",
        command=lambda: open_results_batches_folder(host),
        variant="secondary",
        height=28,
    ).pack(side="right", padx=(8, 0))
    host.batch_warn_var = tk.StringVar(value="")
    host.lbl_batch_warn = tk.Label(
        host.batch_summary_frame,
        textvariable=host.batch_warn_var,
        bg=UI_COLORS["warning_bg"],
        fg=UI_COLORS["warning_fg"],
        font=("Segoe UI", 8, "bold"),
        padx=8,
        pady=4,
        justify="left",
        wraplength=680,
    )


def open_results_batches_folder(host: Any) -> None:
    """Ouvre le répertoire contenant les sous-dossiers batch_XX."""
    ini_path: str = host.current_ini_var.get()
    if not ini_path:
        return
    paths = host.controller.resolve_workspace_paths(ini_path)
    res_dir: str = paths.get("results_dir", "")
    if res_dir:
        os.makedirs(res_dir, exist_ok=True)
        host._open_path_in_os(res_dir)


def apply_batch_summary_payload(host: Any, payload: Dict[str, Any]) -> None:
    """Met à jour et affiche l'encart de bilan synthétique à l'Étape 6."""
    frame = getattr(host, "batch_summary_frame", None)
    if frame is None:
        return
    folders: int = int(payload.get("folders", 0))
    files: int = int(payload.get("files", 0))
    if folders <= 0 or files <= 0:
        frame.pack_forget()
        return
    avg_files = payload.get("avg_files", 0)
    avg_tokens: int = int(payload.get("avg_tokens", 0))
    tok_txt: str = f"{avg_tokens:,}".replace(",", " ")
    host.batch_summary_var.set(
        f"Bilan des lots : {folders} dossier(s) • {files} fichier(s) "
        f"(moyenne : {avg_files} fichier(s) et ~{tok_txt} tokens/dossier)."
    )
    warn_lbl = getattr(host, "lbl_batch_warn", None)
    if bool(payload.get("fragmented")) and warn_lbl is not None:
        req: int = int(payload.get("requested_files", 0))
        host.batch_warn_var.set(
            f"Note : le volume des pièces a limité la moyenne à {avg_files} "
            f"fichier(s)/dossier (plafond demandé : {req}) afin de respecter "
            "le budget de tokens."
        )
        warn_lbl.pack(fill="x", pady=(6, 0))
    elif warn_lbl is not None:
        warn_lbl.pack_forget()
    frame.pack(fill="x", pady=(4, 6))


def handle_batch_summary_line(host: Any, stripped: str) -> bool:
    """Intercepte une ligne [BATCH_SUMMARY] issue du runner CLI."""
    prefix: str = "[BATCH_SUMMARY]"
    if not stripped.startswith(prefix):
        return False
    raw_json: str = stripped[len(prefix) :].strip()
    try:
        data = json.loads(raw_json)
        if isinstance(data, dict):
            apply_batch_summary_payload(host, data)
    except json.JSONDecodeError:
        pass
    return True


def sync_batch_summary_from_disk(host: Any, ini_path: str) -> None:
    """Calcule et affiche le bilan des lots existants depuis results/batch_XX."""
    if getattr(host, "workflow_mode", "ia") == "lawyer":
        apply_batch_summary_payload(host, dict())
        return
    paths = host.controller.resolve_workspace_paths(ini_path)
    res_dir: str = paths.get("results_dir", "")
    if not res_dir or not os.path.isdir(res_dir):
        apply_batch_summary_payload(host, dict())
        return
    folders = [
        os.path.join(res_dir, d)
        for d in sorted(os.listdir(res_dir))
        if d.startswith("batch_") and os.path.isdir(os.path.join(res_dir, d))
    ]
    tot_files: int = 0
    tot_tokens: int = 0
    for folder in folders:
        for fname in os.listdir(folder):
            if not fname.lower().endswith(".txt"):
                continue
            tot_files += 1
            try:
                with open(
                    os.path.join(folder, fname),
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                ) as f_in:
                    tot_tokens += estimate_tokens(f_in.read())
            except OSError:
                continue
    n_fold: int = len(folders)
    avg_f: float = round(tot_files / n_fold, 1) if n_fold else 0.0
    avg_t: int = int(round(tot_tokens / n_fold)) if n_fold else 0
    req: int = int(
        WorkspaceSettingsManager.load_settings(ini_path).get("files_per_folder", 10)
    )
    frag: bool = bool(req > 1 and n_fold > 1 and avg_f < (req * 0.75))
    apply_batch_summary_payload(
        host,
        {
            "folders": n_fold,
            "files": tot_files,
            "avg_files": avg_f,
            "avg_tokens": avg_t,
            "requested_files": req,
            "fragmented": frag,
        },
    )
