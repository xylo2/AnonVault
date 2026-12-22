# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_deanon_page_mixin.py."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, Optional
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_styled_button,
)


class GuiDeanonPageMixin:
    """Écran de désanonymisation des documents retournés par l'IA."""

    pages: Dict[str, Any]

    def _build_page_deanonymize(self) -> None:
        """
        Construit l'écran de désanonymisation avec sélection multiple et clic droit.
        """
        parent = self.pages["deanon"]
        top = make_card(
            parent,
            title="Désanonymiser les documents retournés par l'IA",
            subtitle=(
                "Importez le fichier IA (.txt, .md, .docx, .odt, .rtf) pour restituer"
                " les vraies identités."
            ),  # fmt: skip
            accent_color="#2563eb",
        )
        bar = tk.Frame(top, bg=UI_COLORS["card"])
        bar.pack(fill="x")
        make_styled_button(
            bar,
            text="Ajouter un document IA...",
            command=self._select_deanon_files,
            variant="primary",
        ).pack(side="left", padx=(0, 8))  # type: ignore[attr-defined]
        make_styled_button(
            bar,
            text="Requête IA de suivi...",
            command=self._open_ai_followup_dialog,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))  # type: ignore[attr-defined]
        make_styled_button(
            bar,
            text="Vider la liste",
            command=self._clear_deanon_files,
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        self.deanon_files_var = tk.StringVar(
            value="Aucun document IA sélectionné pour le moment."
        )
        tk.Label(
            top,
            textvariable=self.deanon_files_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", pady=(8, 0))
        table_card = tk.Frame(
            parent,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=4,
            pady=4,
        )
        table_card.pack(fill="both", expand=True, pady=(0, 8))
        cols = ("apply", "token", "proposed", "status", "count", "context")
        self.deanon_tree = ttk.Treeview(
            table_card,
            columns=cols,
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=6,
        )
        self.deanon_tree.tag_configure(
            "kept", background="#ecfdf5", foreground="#065f46"
        )
        self.deanon_tree.tag_configure(
            "ignored", background="#fef2f2", foreground="#991b1b"
        )
        for col_id, lbl, w in (
            ("apply", "ACTIF", 75),
            ("token", "TERME ANONYME", 160),
            ("proposed", "REMPLACEMENT", 180),
            ("status", "STATUT", 145),
            ("count", "OCC.", 55),
            ("context", "EXTRAIT", 210),
        ):
            self.deanon_tree.heading(col_id, text=lbl)
            self.deanon_tree.column(
                col_id,
                width=w,
                anchor="center" if col_id in ("apply", "count") else "w",
            )
        sb = ttk.Scrollbar(
            table_card, orient="vertical", command=self.deanon_tree.yview
        )
        self.deanon_tree.configure(yscrollcommand=sb.set)
        self.deanon_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.enable_selection_checkboxes(self.deanon_tree)
        self.deanon_tree.bind("<<TreeviewSelect>>", self._on_deanon_row_selected)  # type: ignore[attr-defined]
        self.deanon_tree.bind("<Double-1>", lambda _e: self._toggle_deanon_row_apply())  # type: ignore[attr-defined]

        def _on_deanon_space(_e: Any = None) -> Optional[str]:
            """Ignore la bascule si Espace vient d'étendre la sélection."""
            st = getattr(self.deanon_tree, "_space_drag_state", None)
            if isinstance(st, dict) and st.get("moved"):
                return "break"
            self._toggle_deanon_row_apply()  # type: ignore[attr-defined]
            return None

        self.deanon_tree.bind("<space>", _on_deanon_space)
        TreeviewTableHelper.bind_row_context_menu(
            self.deanon_tree,
            lambda sel: [
                (f"Activer / Désactiver ({len(sel)})", self._toggle_deanon_row_apply)
            ],
        )  # type: ignore[attr-defined]

        edit_card = make_card(parent, title="Ajuster la correspondance sélectionnée")
        edit_row = tk.Frame(edit_card, bg=UI_COLORS["card"])
        edit_row.pack(fill="x")
        self.deanon_edit_val_var = tk.StringVar()
        make_modern_entry(edit_row, self.deanon_edit_val_var, width=200).pack(
            side="left", padx=(0, 8)
        )
        self.deanon_alt_var = tk.StringVar(value="Aucun choix probable")
        self.combo_deanon_alts = make_modern_dropdown(
            edit_row,
            self.deanon_alt_var,
            ["Aucun choix probable"],
            width=200,
            command=lambda _v: self._on_deanon_alt_picked(),
        )  # type: ignore[attr-defined]
        self.combo_deanon_alts.pack(side="left", padx=(0, 8))
        make_styled_button(
            edit_row,
            text="Appliquer",
            command=self._apply_deanon_row_edit,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))  # type: ignore[attr-defined]
        make_styled_button(
            edit_row,
            text="Activer / Désactiver",
            command=self._toggle_deanon_row_apply,
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]

        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_row,
            text="<- Retour",
            command=lambda: self._show_page("export"),
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        make_styled_button(
            nav_row,
            text="Constituer dossier complet ->",
            command=lambda: self._show_page("dossier_builder"),
            variant="primary",
        ).pack(side="right", padx=(8, 0))  # type: ignore[attr-defined]
        make_styled_button(
            nav_row,
            text="Générer les fichiers _nominatif",
            command=self._export_deanonymized_files,
            variant="success",
        ).pack(side="right")  # type: ignore[attr-defined]
