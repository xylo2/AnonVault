# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran de gestion des fichiers identiques détectés (Étape 1 bis)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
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
        """Construit la carte d'actions (sur 2 rangées) et le tableau des doublons."""
        parent = self.pages["duplicates"]
        top = make_card(
            parent,
            title="Fichiers identiques détectés (doublons binaires stricts)",
            subtitle=(
                "Double-clic : basculer (Vert = garder, Rouge = ignorer). Clic droit,"
                " Maj/Ctrl+Clic ou Ctrl+A pour un lot."
            ),  # fmt: skip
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
        make_styled_button(
            bar_folder,
            text="Garder en priorité",
            command=self._prioritize_duplicate_folder,  # type: ignore[attr-defined]
            variant="primary",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            bar_folder,
            text="Ignorer ce dossier",
            command=self._ignore_duplicate_folder,  # type: ignore[attr-defined]
            variant="danger_soft",
        ).pack(side="left")
        bar_sel = tk.Frame(top, bg=UI_COLORS["card"])
        bar_sel.pack(fill="x")
        make_styled_button(
            bar_sel,
            text="1 copie / groupe",
            command=self._reset_default_duplicates_selection,  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")
        make_styled_button(
            bar_sel,
            text="✕ Ignorer sélection",
            command=lambda: self._set_selected_duplicates_state(False),  # type: ignore[attr-defined]
            variant="danger_soft",
        ).pack(side="right")
        make_styled_button(
            bar_sel,
            text="✓ Garder sélection",
            command=lambda: self._set_selected_duplicates_state(True),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="right", padx=(0, 6))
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
        headers = (
            ("keep", "STATUT", 95),
            ("group", "GROUPE", 95),
            ("filename", "FICHIER", 200),
            ("size", "TAILLE", 80),
            ("path", "EMPLACEMENT (ABRÉGÉ)", 310),
        )
        for col_id, lbl, w in headers:
            self.duplicate_filter_tree.heading(col_id, text=lbl)
            anc = "center" if col_id in ("keep", "group", "size") else "w"
            self.duplicate_filter_tree.column(col_id, width=w, anchor=anc)
        sb = ttk.Scrollbar(
            table_card,
            orient="vertical",
            command=self.duplicate_filter_tree.yview,
        )
        self.duplicate_filter_tree.configure(yscrollcommand=sb.set)
        self.duplicate_filter_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.bind_trackpad_safe_toggle(
            self.duplicate_filter_tree,
            self._toggle_duplicate_row_by_id,  # type: ignore[attr-defined]
        )
        TreeviewTableHelper.bind_row_context_menu(
            self.duplicate_filter_tree,
            lambda sel: [
                (
                    f"✓ Garder ({len(sel)})",
                    lambda: self._set_selected_duplicates_state(True),
                ),  # type: ignore[attr-defined]
                (
                    f"✕ Ignorer ({len(sel)})",
                    lambda: self._set_selected_duplicates_state(False),
                ),  # type: ignore[attr-defined]
                None,
                (
                    "Conserver 1 copie par groupe",
                    self._reset_default_duplicates_selection,
                ),  # type: ignore[attr-defined]
            ],
        )
        self.duplicate_filter_tree.bind(
            "<space>",
            self._toggle_selected_duplicate_filter,  # type: ignore[attr-defined]
        )
        self.duplicate_filter_tree.bind(
            "<Control-a>",
            self._select_all_duplicates,  # type: ignore[attr-defined]
        )
        self.duplicate_filter_tree.bind(
            "<Control-A>",
            self._select_all_duplicates,  # type: ignore[attr-defined]
        )
        self._bind_duplicate_hover_tooltip()  # type: ignore[attr-defined]

        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_row,
            text="<- Retour (Déposer mes pièces)",
            command=lambda: self._show_page("documents"),
            variant="secondary",  # type: ignore[attr-defined]
        ).pack(side="left")
        make_styled_button(
            nav_row,
            text="Continuer vers Carnets & Contacts ->",
            command=self._save_duplicates_and_continue,
            variant="primary",  # type: ignore[attr-defined]
        ).pack(side="right")

    def _go_back_from_setup(self) -> None:
        """Revient vers Doublons si présents, sinon vers Déposer mes pièces."""
        ini_path: str = getattr(self, "current_ini_var", tk.StringVar()).get()
        dups = self.controller.load_duplicate_file_items(ini_path) if ini_path else []
        if dups:
            self.duplicate_filter_items = dups  # type: ignore[attr-defined]
            self._show_page("duplicates")  # type: ignore[attr-defined]
        else:
            self._show_page("documents")  # type: ignore[attr-defined]
