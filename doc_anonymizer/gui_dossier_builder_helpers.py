# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Aides d'aperçu, de rendu et d'export pour l'écran Dossier complet (Étape 10)."""

import os
from typing import Any, Dict, List, Set
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.gui_source_preview_dialog import (
    SourceFilePreviewDialog,
    extract_source_preview_lines,
)


def preview_selected_dossier_piece(host: Any) -> None:
    """Ouvre l'aperçu des 20 premières lignes de la pièce citée."""
    tree = getattr(host, "dossier_pieces_tree", None)
    sel = tree.selection() if tree is not None else ()
    if not sel:
        return
    iid: str = str(next(iter(sel)))
    items: List[Dict[str, Any]] = getattr(host, "dossier_cited_items", list())
    if not iid.isdigit() or not (0 <= int(iid) < len(items)):
        return
    item = items[int(iid)]
    target_p: str = str(
        item.get("source_path") or item.get("extracted_file") or ""
    ).strip()
    if target_p and os.path.isfile(target_p):
        lines: List[str] = extract_source_preview_lines(target_p, max_lines=20)
        SourceFilePreviewDialog(host, target_p, lines)


def import_ai_report_for_dossier(host: Any, fdialog: Any) -> None:
    """Importe un fichier compte-rendu IA (.txt, .md, .docx, .odt, .rtf)."""
    picked: str = fdialog.askopenfilename(
        parent=host,
        title="Importer le compte-rendu de l'IA",
        filetypes=[
            ("Documents pris en charge", "*.txt *.md *.docx *.odt *.rtf"),
            ("Tous les fichiers", "*.*"),
        ],
    )
    if picked and os.path.isfile(picked):
        host.txt_dossier_ai_input.delete("1.0", "end")
        host.txt_dossier_ai_input.insert(
            "1.0", DocumentDeanonymizer.read_document_text(picked)
        )
        host._analyze_dossier_builder_text()


def render_dossier_pieces_tree(host: Any) -> None:
    """Affiche les pièces citées dans le tableau de contrôle."""
    if not hasattr(host, "dossier_pieces_tree"):
        return
    tree = host.dossier_pieces_tree
    for iid in tree.get_children():
        tree.delete(iid)
    items: List[Dict[str, Any]] = getattr(host, "dossier_cited_items", list())
    kept_cnt: int = 0
    for idx, it in enumerate(items):
        is_kept: bool = bool(it.get("selected", True))
        kept_cnt += int(is_kept)
        tree.insert(
            "",
            "end",
            iid=str(idx),
            values=(
                "✓ Oui" if is_kept else "✕ Non",
                it.get("anon_ref", ""),
                it.get("real_label", ""),
                it.get("period", ""),
                it.get("status", ""),
            ),
            tags=("kept" if is_kept else "ignored",),
        )
    if hasattr(host, "dossier_builder_summary_var"):
        host.dossier_builder_summary_var.set(
            f"{kept_cnt} pièce(s) retenue(s) sur {len(items)} référence(s)."
        )


def export_complete_dossier_ui(host: Any, msgbox: Any) -> None:
    """Génère le dossier complet nominatif et ouvre son emplacement."""
    ini_path: str = host.current_ini_var.get()
    if not ini_path:
        return
    raw_txt: str = host.txt_dossier_ai_input.get("1.0", "end-1c").strip()
    if not raw_txt:
        msgbox.showwarning(
            "Compte-rendu requis",
            "Collez ou importez d'abord le compte-rendu de l'IA.",
        )
        return
    if not getattr(host, "_dossier_nominative_report", ""):
        host._analyze_dossier_builder_text()
    selected_set: Set[str] = {
        str(it["extracted_file"])
        for it in getattr(host, "dossier_cited_items", list())
        if it.get("selected") and it.get("extracted_file")
    }
    if not selected_set:
        msgbox.showwarning(
            "Aucune pièce retenue",
            "Cochez au moins une pièce à inclure dans le dossier.",
        )
        return
    dedup_var = getattr(host, "dossier_dedup_history_var", None)
    dedup_hist: bool = bool(dedup_var.get()) if dedup_var is not None else True
    count, out_dir, zip_path = host.controller.build_complete_dossier_from_ai(
        ini_path=ini_path,
        nominative_report_text=host._dossier_nominative_report,
        selected_extracted_files=selected_set,
        create_zip=bool(host.dossier_create_zip_var.get()),
        deduplicate_email_history=dedup_hist,
    )
    zip_info: str = f"\nArchive ZIP : {os.path.basename(zip_path)}" if zip_path else ""
    msgbox.showinfo(
        "Dossier complet généré",
        f"{count} pièce(s) assemblée(s) dans :\n{out_dir}{zip_info}",
    )
    host._open_path_in_os(out_dir)
