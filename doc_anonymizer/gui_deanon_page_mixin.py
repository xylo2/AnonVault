# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écran de désanonymisation des documents retournés par l'IA (Étape 9)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict, Optional
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_styled_button,
)
from doc_anonymizer.gui_paginated_page_helper import build_step_footer_nav
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


class GuiDeanonPageMixin:
    """Écran de désanonymisation des documents retournés par l'IA."""

    pages: Dict[str, Any]

    def _focus_deanon_edit_entry(self, _event: Any = None) -> str:
        """Sélectionne la ligne et place le focus sur le champ d'édition."""
        me: Any = self
        me._on_deanon_row_selected()
        entry = getattr(self, "ent_deanon_edit_val", None)
        if entry is not None:
            entry.focus_set()
        return "break"

    def _bind_deanon_tree_events(self) -> None:
        """Associe Double-clic/Entrée (édition) et Espace (bascule)."""
        me: Any = self
        self.deanon_tree.bind("<<TreeviewSelect>>", me._on_deanon_row_selected)
        self.deanon_tree.bind("<Double-1>", self._focus_deanon_edit_entry)
        self.deanon_tree.bind("<Return>", self._focus_deanon_edit_entry)

        def _on_deanon_space(_e: Any = None) -> Optional[str]:
            """Ignore la bascule si Espace vient d'étendre la sélection."""
            st = getattr(self.deanon_tree, "_space_drag_state", None)
            if isinstance(st, dict) and st.get("moved"):
                return "break"
            me._toggle_deanon_row_apply()
            return None

        self.deanon_tree.bind("<space>", _on_deanon_space)
        on_tog = me._toggle_deanon_row_apply
        TreeviewTableHelper.bind_row_context_menu(
            self.deanon_tree,
            lambda sel: [
                ("Modifier la correspondance", self._focus_deanon_edit_entry),
                (f"Activer / Désactiver ({len(sel)})", on_tog),
            ],
        )

    def _build_deanon_table_section(self, parent: Any) -> None:
        """Construit le tableau central des correspondances IA."""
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
            ("status", "STATUT", 165),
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
        self._bind_deanon_tree_events()

    def _build_deanon_edit_and_nav(self, parent: Any) -> None:
        """Construit la carte d'édition et la navigation de l'Étape 9."""
        me: Any = self
        edit_card = make_card(parent, title="Ajuster la correspondance sélectionnée")
        edit_row = tk.Frame(edit_card, bg=UI_COLORS["card"])
        edit_row.pack(fill="x")
        self.deanon_edit_val_var = tk.StringVar()
        self.ent_deanon_edit_val = make_modern_entry(
            edit_row, self.deanon_edit_val_var, width=200
        )
        self.ent_deanon_edit_val.pack(side="left", padx=(0, 8))
        self.deanon_alt_var = tk.StringVar(value="Aucun choix probable")
        self.combo_deanon_alts = make_modern_dropdown(
            edit_row,
            self.deanon_alt_var,
            ["Aucun choix probable"],
            width=200,
            command=lambda _v: me._on_deanon_alt_picked(),
        )
        btn_apply = make_styled_button(
            edit_row,
            text="Appliquer",
            command=me._apply_deanon_row_edit,
            variant="secondary",
        )
        btn_apply.pack(side="left", padx=(0, 8))
        self.combo_deanon_alts._pack_before_widget = btn_apply
        make_styled_button(
            edit_row,
            text="Activer / Désactiver",
            command=me._toggle_deanon_row_apply,
            variant="secondary",
        ).pack(side="left")
        on_back = lambda: me._show_page("export")
        on_next = lambda: me._show_page("dossier_builder")
        extra_btn = (
            "Générer les fichiers _nominatif",
            me._export_deanonymized_files,
            "success",
        )
        build_step_footer_nav(
            parent,
            "<- Retour",
            on_back,
            "Constituer dossier complet ->",
            on_next,
            pad_top=2,
            extra_right_btn=extra_btn,
        )

    def _build_page_deanonymize(self) -> None:
        """Construit l'écran de désanonymisation avec édition et bascule."""
        me: Any = self
        parent = self.pages["deanon"]
        top = make_card(
            parent,
            title="Désanonymiser les documents retournés par l'IA",
            subtitle=(
                "Double-clic / Entrée : Modifier la correspondance • "
                "Espace : Activer / Désactiver."
            ),
            accent_color="#2563eb",
        )
        bar = tk.Frame(top, bg=UI_COLORS["card"])
        bar.pack(fill="x")
        actions = (
            ("Ajouter un document IA...", me._select_deanon_files, "primary"),
            ("Requête IA de suivi...", me._open_ai_followup_dialog, "secondary"),
            ("Vider la liste", me._clear_deanon_files, "secondary"),
        )
        for txt_b, cmd_b, var_b in actions:
            make_styled_button(bar, text=txt_b, command=cmd_b, variant=var_b).pack(
                side="left", padx=(0, 8)
            )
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
        self._build_deanon_table_section(parent)
        self._build_deanon_edit_and_nav(parent)
