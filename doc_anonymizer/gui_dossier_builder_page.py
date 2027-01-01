# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran final : constituer un dossier complet nominatif depuis l'IA."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Dict, List
from doc_anonymizer.gui_dossier_builder_helpers import (
    export_complete_dossier_ui,
    import_ai_report_for_dossier,
    preview_selected_dossier_piece,
    render_dossier_pieces_tree,
)
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from desktop_app_kit import UI_COLORS, make_card, make_styled_button


class GuiDossierBuilderPageMixin:
    """Écran d'analyse d'un retour IA et d'export d'un dossier complet."""

    pages: Dict[str, Any]
    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _preview_selected_dossier_piece(self, _event: object = None) -> None:
        """Ouvre l'aperçu des 20 premières lignes de la pièce citée."""
        preview_selected_dossier_piece(self)

    def _bind_dossier_tree_events(self) -> None:
        """Associe Double-clic/Entrée (aperçu) et Espace (inclusion)."""
        tree = self.dossier_pieces_tree
        tree.bind("<Double-1>", self._preview_selected_dossier_piece)
        tree.bind("<Return>", self._preview_selected_dossier_piece)
        tree.bind("<space>", lambda _e: self._toggle_selected_dossier_pieces())
        TreeviewTableHelper.bind_row_context_menu(
            tree,
            lambda sel: [
                ("Aperçu rapide (20 lignes)", self._preview_selected_dossier_piece),
                (
                    f"Inclure / Exclure ({len(sel)})",
                    self._toggle_selected_dossier_pieces,
                ),
            ],
        )

    def _build_dossier_table_section(self, parent: Any) -> None:
        """Construit le tableau des pièces citées."""
        card = tk.Frame(
            parent,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        card.pack(fill="both", expand=True, pady=(0, 8))
        self.dossier_pieces_tree = ttk.Treeview(
            card,
            columns=("keep", "anon_ref", "real_file", "period", "status"),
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
            self.dossier_pieces_tree.column(
                cid,
                width=w,
                anchor=anc,  # type: ignore[arg-type]
            )
        sb = ttk.Scrollbar(
            card, orient="vertical", command=self.dossier_pieces_tree.yview
        )
        self.dossier_pieces_tree.configure(yscrollcommand=sb.set)
        self.dossier_pieces_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.enable_selection_checkboxes(self.dossier_pieces_tree)
        self._bind_dossier_tree_events()

    def _build_dossier_toolbar(self, top: tk.Frame) -> None:
        """Construit la barre d'actions de saisie du compte-rendu IA."""
        bar_in = tk.Frame(top, bg=UI_COLORS["card"])
        bar_in.pack(fill="x", pady=(0, 6))
        buttons = (
            (
                "Importer un fichier IA...",
                self._import_ai_report_for_dossier,
                "secondary",
            ),
            (
                "Analyser & résoudre les pièces",
                self._analyze_dossier_builder_text,
                "primary",
            ),
            ("Aperçu rapide", self._preview_selected_dossier_piece, "secondary"),
            ("Effacer", self._clear_dossier_builder, "ghost"),
        )
        for txt_b, cmd_b, var_b in buttons:
            make_styled_button(bar_in, text=txt_b, command=cmd_b, variant=var_b).pack(
                side="left", padx=(0, 8)
            )

    def _build_dossier_input_card(self, parent: Any) -> None:
        """Construit la carte supérieure de saisie du compte-rendu IA."""
        top = make_card(
            parent,
            title="Constituer un dossier complet depuis le compte-rendu IA",
            subtitle=(
                "Double-clic / Entrée : Aperçu rapide • Espace : Inclure / Exclure"
                " • Collez ou importez la réponse de l'IA."
            ),
            accent_color="#059669",
        )
        self._build_dossier_toolbar(top)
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

    def _build_page_dossier_builder(self) -> None:
        """Construit l'écran final d'assemblage du dossier complet."""
        parent = self.pages["dossier_builder"]
        self._build_dossier_input_card(parent)
        self._build_dossier_table_section(parent)
        opt_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        opt_row.pack(fill="x", pady=(0, 4))
        self.dossier_dedup_history_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            opt_row,
            text="Masquer les historiques de courriels déjà présents dans le dossier",
            variable=self.dossier_dedup_history_var,
            bg=UI_COLORS["bg"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 2))
        self.dossier_create_zip_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            opt_row,
            text="Générer également une archive .zip prête à transmettre",
            variable=self.dossier_create_zip_var,
            bg=UI_COLORS["bg"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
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
        """Importe un fichier compte-rendu IA."""
        import_ai_report_for_dossier(self, filedialog)

    def _clear_dossier_builder(self) -> None:
        """Vide la zone de texte et le tableau des pièces du constructeur."""
        self.txt_dossier_ai_input.delete("1.0", "end")
        self.dossier_cited_items: List[Dict[str, Any]] = list()
        self._dossier_nominative_report: str = ""
        self._render_dossier_pieces_tree()

    def _analyze_dossier_builder_text(self) -> None:
        """Désanonymise le compte-rendu IA et résout les pièces citées."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        raw_txt: str = self.txt_dossier_ai_input.get("1.0", "end-1c").strip()
        if not raw_txt:
            self.dossier_cited_items = list()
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
        render_dossier_pieces_tree(self)

    def _toggle_dossier_piece_by_id(self, row_id: str) -> None:
        """Inverse l'inclusion d'une pièce citée."""
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", list())
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items):
            items[int(row_id)]["selected"] = not bool(
                items[int(row_id)].get("selected", True)
            )
            self._render_dossier_pieces_tree()

    def _toggle_selected_dossier_pieces(self) -> None:
        """Inverse en lot les pièces sélectionnées dans le tableau."""
        items: List[Dict[str, Any]] = getattr(self, "dossier_cited_items", list())
        changed: bool = False
        for iid in self.dossier_pieces_tree.selection():
            if str(iid).isdigit() and 0 <= int(iid) < len(items):
                items[int(iid)]["selected"] = not bool(
                    items[int(iid)].get("selected", True)
                )
                changed = True
        if changed:
            self._render_dossier_pieces_tree()

    def _export_complete_dossier_ui(self) -> None:
        """Génère le dossier complet nominatif et ouvre son emplacement."""
        export_complete_dossier_ui(self, messagebox)
