# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran de gestion des fichiers identiques détectés (Étape 1 bis)."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, List
from doc_anonymizer.gui_paginated_page_helper import attach_fixed_page_banner
from doc_anonymizer.gui_source_preview_dialog import (
    SourceFilePreviewDialog,
    extract_source_preview_lines,
)
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_styled_button,
)


class GuiDuplicatesPageMixin:
    """Construit l'écran interactif des doublons binaires (Étape 1 bis)."""

    pages: Dict[str, Any]
    controller: Any

    def _build_page_duplicates(self) -> None:
        """Construit la carte d'actions et le tableau des doublons."""
        parent = self.pages["duplicates"]
        top = make_card(
            parent,
            title="Fichiers identiques détectés (doublons binaires stricts)",
            subtitle=(
                "Double-clic / Entrée : Aperçu rapide • Espace : Basculer "
                "(Vert = garder, Rouge = ignorer) • Clic droit ou Ctrl+A."
            ),
            accent_color="#d97706",
        )
        self.dup_filter_summary_var = tk.StringVar(value="0 doublon(s).")
        tk.Label(
            top,
            textvariable=self.dup_filter_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", pady=(0, 6))
        banner = attach_fixed_page_banner(
            self,
            top,
            "duplicates",
            "Analyse des doublons (empreintes SHA-256) en cours...",
        )
        self.dups_loading_box, self.dups_loading_text_var, self.dups_loading_pbar = (
            banner
        )
        self._build_duplicates_folder_bar(top)
        self._build_duplicates_selection_bar(top)
        self._build_duplicates_table(parent)
        self._build_duplicates_nav_row(parent)

    def _preview_selected_duplicate_file(self, _event: object = None) -> None:
        """Ouvre l'aperçu des 20 premières lignes du doublon sélectionné."""
        tree = getattr(self, "duplicate_filter_tree", None)
        sel = tree.selection() if tree is not None else ()
        if not sel:
            return
        iid: str = str(next(iter(sel)))
        items_list: List[Dict[str, Any]] = getattr(self, "duplicate_filter_items", [])
        if not iid.isdigit() or not (0 <= int(iid) < len(items_list)):
            return
        target_p: str = str(items_list[int(iid)].get("path") or "")
        if target_p and os.path.isfile(target_p):
            lines: List[str] = extract_source_preview_lines(target_p, max_lines=20)
            SourceFilePreviewDialog(self, target_p, lines)  # type: ignore[arg-type]

    def _build_duplicates_folder_bar(self, top: tk.Frame) -> None:
        """Construit la barre d'actions groupées par dossier discriminant."""
        bar_folder = tk.Frame(top, bg=UI_COLORS["card"])
        bar_folder.pack(fill="x", pady=(0, 6))
        tk.Label(
            bar_folder,
            text="Dossier :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left", padx=(0, 6))
        self.dup_priority_folder_var = tk.StringVar(value="Aucun sous-dossier")
        self.combo_dup_folder = make_modern_dropdown(
            bar_folder, self.dup_priority_folder_var, ["Aucun sous-dossier"], width=190
        )
        self.combo_dup_folder.pack(side="left", padx=(0, 6))
        me: Any = self
        make_styled_button(
            bar_folder,
            text="Garder en priorité",
            command=me._prioritize_duplicate_folder,
            variant="primary",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            bar_folder,
            text="Ignorer ce dossier",
            command=me._ignore_duplicate_folder,
            variant="danger_soft",
        ).pack(side="left")

    def _build_duplicates_selection_bar(self, top: tk.Frame) -> None:
        """Construit la barre d'actions sur la sélection de doublons."""
        me: Any = self
        bar_sel = tk.Frame(top, bg=UI_COLORS["card"])
        bar_sel.pack(fill="x")
        make_styled_button(
            bar_sel,
            text="1 copie / groupe",
            command=me._reset_default_duplicates_selection,
            variant="secondary",
        ).pack(side="left")
        make_styled_button(
            bar_sel,
            text="Aperçu rapide",
            command=self._preview_selected_duplicate_file,
            variant="secondary",
        ).pack(side="left", padx=(6, 0))
        make_styled_button(
            bar_sel,
            text="✕ Ignorer sélection",
            command=lambda: me._set_selected_duplicates_state(False),
            variant="danger_soft",
        ).pack(side="right")
        make_styled_button(
            bar_sel,
            text="✓ Garder sélection",
            command=lambda: me._set_selected_duplicates_state(True),
            variant="secondary",
        ).pack(side="right", padx=(0, 6))

    def _build_duplicates_table(self, parent: Any) -> None:
        """Construit le tableau Treeview des doublons."""
        table_card = tk.Frame(
            parent,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        table_card.pack(fill="both", expand=True, pady=(0, 8))
        cols = ("keep", "group", "filename", "size", "path")
        self.duplicate_filter_tree = ttk.Treeview(
            table_card,
            columns=cols,
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=8,
        )
        for col_id, lbl, w in (
            ("keep", "STATUT", 95),
            ("group", "GROUPE", 95),
            ("filename", "FICHIER", 200),
            ("size", "TAILLE", 80),
            ("path", "EMPLACEMENT (ABRÉGÉ)", 310),
        ):
            self.duplicate_filter_tree.heading(col_id, text=lbl)
            anc = "center" if col_id in ("keep", "group", "size") else "w"
            self.duplicate_filter_tree.column(col_id, width=w, anchor=anc)
        sb = ttk.Scrollbar(
            table_card, orient="vertical", command=self.duplicate_filter_tree.yview
        )
        self.duplicate_filter_tree.configure(yscrollcommand=sb.set)
        self.duplicate_filter_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.enable_selection_checkboxes(self.duplicate_filter_tree)
        self._bind_duplicates_table_events()

    def _bind_duplicates_table_events(self) -> None:
        """Associe les événements souris, menu contextuel et clavier au tableau."""
        me: Any = self
        tree = self.duplicate_filter_tree
        tree.bind("<Double-1>", self._preview_selected_duplicate_file)
        tree.bind("<Return>", self._preview_selected_duplicate_file)
        TreeviewTableHelper.bind_row_context_menu(
            tree,
            lambda sel: [
                ("Aperçu rapide (20 lignes)", self._preview_selected_duplicate_file),
                None,
                (
                    f"✓ Garder ({len(sel)})",
                    lambda: me._set_selected_duplicates_state(True),
                ),
                (
                    f"✕ Ignorer ({len(sel)})",
                    lambda: me._set_selected_duplicates_state(False),
                ),
                None,
                (
                    "Conserver 1 copie par groupe",
                    me._reset_default_duplicates_selection,
                ),
            ],
        )
        tree.bind("<space>", me._toggle_selected_duplicate_filter)
        tree.bind("<Control-a>", me._select_all_duplicates)
        tree.bind("<Control-A>", me._select_all_duplicates)
        me._bind_duplicate_hover_tooltip()

    def _build_duplicates_nav_row(self, parent: Any) -> None:
        """Construit les boutons de navigation bas de page Doublons."""
        me: Any = self
        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_row,
            text="<- Retour (Déposer mes pièces)",
            command=lambda: me._show_page("documents"),
            variant="secondary",
        ).pack(side="left")
        make_styled_button(
            nav_row,
            text="Continuer vers Carnets & Contacts ->",
            command=me._save_duplicates_and_continue,
            variant="primary",
        ).pack(side="right")

    def _go_back_from_setup(self) -> None:
        """Revient vers Doublons si présents, sinon vers Déposer mes pièces."""
        me: Any = self
        ini_path: str = getattr(self, "current_ini_var", tk.StringVar()).get()
        dups = self.controller.load_duplicate_file_items(ini_path) if ini_path else []
        if dups:
            self.duplicate_filter_items = dups
            me._show_page("duplicates")
        else:
            me._show_page("documents")
