# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran final : constituer un dossier complet nominatif depuis le compte-rendu IA."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List, Set
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import UI_COLORS, make_card, make_styled_button


class GuiDossierBuilderPageMixin:
    """Écran permettant d'analyser un retour IA et d'exporter un dossier complet."""

    pages: Dict[str, Any]
    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _build_page_dossier_builder(self) -> None:
        """
        Construit l'écran « Constituer un dossier complet depuis le compte-rendu IA ».
        """
        parent = self.pages["dossier_builder"]
        top = make_card(
            parent,
            title="Constituer un dossier complet depuis le compte-rendu IA",
            subtitle=(
                "Collez la réponse de l'IA ou importez son fichier (.txt, .md, .docx,"
                " .odt, .rtf), vérifiez les pièces citées et exportez le dossier."
            ),  # fmt: skip
            accent_color="#059669",
        )
        bar_in = tk.Frame(top, bg=UI_COLORS["card"])
        bar_in.pack(fill="x", pady=(0, 6))
        make_styled_button(
            bar_in,
            text="Importer un fichier IA...",
            command=self._import_ai_report_for_dossier,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            bar_in,
            text="Analyser & résoudre les pièces",
            command=self._analyze_dossier_builder_text,
            variant="primary",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            bar_in, text="Effacer", command=self._clear_dossier_builder, variant="ghost"
        ).pack(side="left")

        self.txt_dossier_ai_input = tk.Text(
            top,
            height=5,
            wrap="word",
            font=("Segoe UI", 9),
            bg="#ffffff",
            fg="#0f172a",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=UI_COLORS["border_strong"],
            padx=10,
            pady=8,
        )
        self.txt_dossier_ai_input.pack(fill="x", pady=(0, 4))
        self.dossier_builder_summary_var = tk.StringVar(value="0 pièce citée détectée.")
        tk.Label(
            top,
            textvariable=self.dossier_builder_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w")

        table_card = tk.Frame(
            parent,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        table_card.pack(fill="both", expand=True, pady=(0, 8))
        cols = ("keep", "anon_ref", "real_file", "period", "status")
        self.dossier_pieces_tree = ttk.Treeview(
            table_card,
            columns=cols,
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=6,
        )
        self.dossier_pieces_tree.tag_configure(
            "kept", background="#ecfdf5", foreground="#065f46"
        )
        self.dossier_pieces_tree.tag_configure(
            "ignored", background="#fef2f2", foreground="#991b1b"
        )
        for cid, lbl, w, anc in (
            ("keep", "INCLURE", 80, "center"),
            ("anon_ref", "RÉFÉRENCE ANONYMISÉE (IA)", 220, "w"),
            ("real_file", "FICHIER ORIGINAL RÉEL", 220, "w"),
            ("period", "PÉRIODE", 95, "center"),
            ("status", "STATUT", 145, "center"),
        ):
            self.dossier_pieces_tree.heading(cid, text=lbl)
            self.dossier_pieces_tree.column(cid, width=w, anchor=anc)  # type: ignore[arg-type]
        sb = ttk.Scrollbar(
            table_card, orient="vertical", command=self.dossier_pieces_tree.yview
        )
        self.dossier_pieces_tree.configure(yscrollcommand=sb.set)
        self.dossier_pieces_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.bind_trackpad_safe_toggle(
            self.dossier_pieces_tree, self._toggle_dossier_piece_by_id
        )
        TreeviewTableHelper.bind_row_context_menu(
            self.dossier_pieces_tree,
            lambda sel: [
                (
                    f"Inclure / Exclure ({len(sel)})",
                    self._toggle_selected_dossier_pieces,
                )
            ],
        )

        opt_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        opt_row.pack(fill="x", pady=(0, 4))
        self.dossier_create_zip_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            opt_row,
            text="Générer également une archive .zip prête à transmettre",
            variable=self.dossier_create_zip_var,
            bg=UI_COLORS["bg"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_row,
            text="<- Retour (Désanonymiser IA)",
            command=lambda: self._show_page("deanon"),
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        make_styled_button(
            nav_row,
            text="Constituer le dossier complet ->",
            command=self._export_complete_dossier_ui,
            variant="success",
        ).pack(side="right")

    def _import_ai_report_for_dossier(self) -> None:
        """Importe un fichier compte-rendu IA (.txt, .md, .docx, .odt, .rtf)."""
        picked: str = filedialog.askopenfilename(
            parent=self,  # type: ignore[arg-type]
            title="Importer le compte-rendu de l'IA",
            filetypes=[
                ("Documents pris en charge", "*.txt *.md *.docx *.odt *.rtf"),
                ("Tous les fichiers", "*.*"),
            ],
        )
        if not picked or not os.path.isfile(picked):
            return
        content: str = DocumentDeanonymizer.read_document_text(picked)
        self.txt_dossier_ai_input.delete("1.0", "end")
        self.txt_dossier_ai_input.insert("1.0", content)
        self._analyze_dossier_builder_text()

    def _clear_dossier_builder(self) -> None:
        """Vide la zone de texte et le tableau des pièces du constructeur."""
        self.txt_dossier_ai_input.delete("1.0", "end")
        self.dossier_cited_items: List[Dict[str, Any]] = []
        self._dossier_nominative_report: str = ""
        self._render_dossier_pieces_tree()

    def _analyze_dossier_builder_text(self) -> None:
        """Désanonymise le compte-rendu IA et résout les pièces citées."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        raw_txt: str = self.txt_dossier_ai_input.get("1.0", "end-1c").strip()
        if not raw_txt:
            self.dossier_cited_items = []
            self._dossier_nominative_report = ""
            self._render_dossier_pieces_tree()
            return
        nom_txt, cited = self.controller.analyze_ai_report_for_dossier(
            ini_path, raw_txt
        )
        self._dossier_nominative_report = nom_txt
        self.dossier_cited_items = cited
        self._render_dossier_pieces_tree()
        self.status_var.set(
            f"Analyse terminée : {len(cited)} pièce(s) citée(s) résolue(s)."
        )

    def _render_dossier_pieces_tree(self) -> None:
        """Affiche les pièces citées dans le tableau de contrôle."""
        if not hasattr(self, "dossier_pieces_tree"):
            return
        tree = self.dossier_pieces_tree
        for iid in tree.get_children():
            tree.delete(iid)
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", [])
        kept_cnt: int = 0
        for idx, it in enumerate(items):
            is_kept: bool = bool(it.get("selected", True))
            if is_kept:
                kept_cnt += 1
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
        if hasattr(self, "dossier_builder_summary_var"):
            self.dossier_builder_summary_var.set(
                (
                    f"{kept_cnt} pièce(s) retenue(s) sur {len(items)} référence(s)"
                    " détectée(s)."  # fmt: skip
                )
            )

    def _toggle_dossier_piece_by_id(self, row_id: str) -> None:
        """Inverse l'inclusion d'une pièce citée au double-clic."""
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items):
            idx: int = int(row_id)
            items[idx]["selected"] = not bool(items[idx].get("selected", True))
            self._render_dossier_pieces_tree()

    def _toggle_selected_dossier_pieces(self) -> None:
        """Inverse en lot les pièces sélectionnées dans le tableau."""
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", [])
        changed: bool = False
        for iid in self.dossier_pieces_tree.selection():
            if str(iid).isdigit() and 0 <= int(iid) < len(items):
                idx: int = int(iid)
                items[idx]["selected"] = not bool(items[idx].get("selected", True))
                changed = True
        if changed:
            self._render_dossier_pieces_tree()

    def _export_complete_dossier_ui(self) -> None:
        """Génère le dossier complet nominatif et ouvre son emplacement."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        raw_txt: str = self.txt_dossier_ai_input.get("1.0", "end-1c").strip()
        if not raw_txt:
            messagebox.showwarning(
                "Compte-rendu requis",
                "Collez ou importez d'abord le compte-rendu de l'IA.",
            )
            return
        if not getattr(self, "_dossier_nominative_report", ""):
            self._analyze_dossier_builder_text()
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", [])
        selected_set: Set[str] = {
            str(it["extracted_file"])
            for it in items
            if it.get("selected") and it.get("extracted_file")
        }
        if not selected_set:
            messagebox.showwarning(
                "Aucune pièce retenue",
                "Cochez au moins une pièce à inclure dans le dossier.",
            )
            return
        count, out_dir, zip_path = self.controller.build_complete_dossier_from_ai(
            ini_path=ini_path,
            nominative_report_text=self._dossier_nominative_report,
            selected_extracted_files=selected_set,
            create_zip=bool(self.dossier_create_zip_var.get()),
        )
        zip_info: str = (
            f"\nArchive ZIP : {os.path.basename(zip_path)}" if zip_path else ""
        )
        messagebox.showinfo(
            "Dossier complet généré",
            f"{count} pièce(s) assemblée(s) dans :\n{out_dir}{zip_info}",
        )
        self._open_path_in_os(out_dir)  # type: ignore[attr-defined]
