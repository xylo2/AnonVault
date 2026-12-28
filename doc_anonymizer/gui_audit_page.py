# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écran de contrôle qualité humain des noms propres résiduels (Étape 7)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_card,
    make_modern_entry,
    make_styled_button,
)


class GuiAuditPageMixin:
    """Construit l'interface de révision des noms propres résiduels."""

    pages: Dict[str, Any]

    def _bind_audit_tree_shortcuts(self) -> None:
        """Associe les raccourcis clavier et menus contextuels au tableau."""
        on_prev = self._open_before_after_preview  # type: ignore[attr-defined]
        on_app = self._approve_selected_audit  # type: ignore[attr-defined]
        on_exc = self._exclude_selected_audit  # type: ignore[attr-defined]
        on_sel = self._select_all_audit_rows  # type: ignore[attr-defined]
        on_row = self._on_audit_row_selected  # type: ignore[attr-defined]
        self.audit_tree.bind("<<TreeviewSelect>>", on_row)
        self.audit_tree.bind("<Double-1>", lambda _e: on_prev())
        self.audit_tree.bind("<Return>", lambda _e: on_prev())
        for key_seq, cb in (
            ("m", on_app),
            ("M", on_app),
            ("i", on_exc),
            ("I", on_exc),
            ("<Delete>", on_exc),
        ):
            self.audit_tree.bind(key_seq, lambda _e, fn=cb: fn())
        self.audit_tree.bind("<Control-a>", on_sel)
        self.audit_tree.bind("<Control-A>", on_sel)
        TreeviewTableHelper.bind_row_context_menu(
            self.audit_tree,
            lambda sel: [
                ("Voir dans le document (Avant / Après)", on_prev),
                None,
                (f"Valider le remplacement ({len(sel)})", on_app),
                (f"Ignorer comme faux positif ({len(sel)})", on_exc),
            ],
        )

    def _build_audit_table_card(self, parent: Any) -> None:
        """Construit le tableau central des candidats d'audit et ses raccourcis."""
        table_card = tk.Frame(
            parent,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=4,
            pady=2,
        )
        table_card.pack(fill="both", expand=True, pady=(0, 6))
        self.audit_tree = ttk.Treeview(
            table_card,
            columns=("occ", "candidate", "alias"),
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=5,
        )
        for cid, lbl, w, anc in (
            ("occ", "OCC.", 70, "center"),
            ("candidate", "NOM DÉTECTÉ DANS LES TEXTES", 310, "w"),
            ("alias", "REMPLACEMENT PROPOSÉ", 310, "w"),
        ):
            self.audit_tree.heading(cid, text=lbl)
            self.audit_tree.column(cid, width=w, anchor=anc)  # type: ignore[arg-type]
        sb = ttk.Scrollbar(table_card, orient="vertical", command=self.audit_tree.yview)
        self.audit_tree.configure(yscrollcommand=sb.set)
        self.audit_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.enable_selection_checkboxes(self.audit_tree)
        self._bind_audit_tree_shortcuts()

    def _build_audit_actions_bar(self, parent: Any) -> None:
        """Construit la carte de décision rapide sur la sélection."""
        on_app = self._approve_selected_audit  # type: ignore[attr-defined]
        on_exc = self._exclude_selected_audit  # type: ignore[attr-defined]
        act_card = make_card(parent, title="Décision rapide sur la sélection")
        act_row = tk.Frame(act_card, bg=UI_COLORS["card"])
        act_row.pack(fill="x")
        tk.Label(
            act_row,
            text="Remplacer par :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left", padx=(0, 8))
        self.audit_alias_edit_var = tk.StringVar()
        make_modern_entry(act_row, self.audit_alias_edit_var, width=220).pack(
            side="left", padx=(0, 10)
        )
        make_styled_button(
            act_row,
            text="Valider le remplacement",
            command=on_app,
            variant="primary",
            tooltip="Enregistre la formule de remplacement (touche M).",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            act_row,
            text="Ignorer (faux positifs)",
            command=on_exc,
            variant="secondary",
            tooltip="Ignore ce terme et l'ajoute aux mots exclus (touche I).",
        ).pack(side="left")

    def _build_audit_nav_bar(self, parent: Any) -> None:
        """Construit la barre de navigation inférieure de l'Étape 7."""
        show_fn = self._show_page  # type: ignore[attr-defined]
        on_next = self._apply_audit_and_go_export  # type: ignore[attr-defined]
        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x")
        make_styled_button(
            nav_row,
            text="<- Retour (Traitement)",
            command=lambda: show_fn("run"),
            variant="secondary",
        ).pack(side="left")
        make_styled_button(
            nav_row,
            text="Export carnet (facultatif) ->",
            command=lambda: show_fn("contacts_export"),
            variant="secondary",
        ).pack(side="right", padx=(8, 0))
        make_styled_button(
            nav_row,
            text="Appliquer et passer aux résultats ->",
            command=on_next,
            variant="success",
        ).pack(side="right")

    def _build_page_audit(self) -> None:
        """Construit l'écran de contrôle qualité humain des noms résiduels."""
        parent = self.pages["audit"]
        top = make_card(
            parent,
            title="Contrôle qualité humain — Vérifier les noms propres restants",
            subtitle=(
                "Entrée = Avant/Après, M = Valider remplacement, I = Ignorer"
                " (Maj/Ctrl+Clic, Espace+Flèches, Ctrl+A ou clic droit)."
            ),
            accent_color="#2563eb",
        )
        bar = tk.Frame(top, bg=UI_COLORS["card"])
        bar.pack(fill="x")
        self.audit_count_var = tk.StringVar(value="0 élément(s) à vérifier.")
        tk.Label(
            bar,
            textvariable=self.audit_count_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        make_styled_button(
            bar,
            text="Voir dans le document (Avant / Après)",
            command=self._open_before_after_preview,  # type: ignore[attr-defined]
            variant="primary",
        ).pack(side="right", padx=(6, 0))
        make_styled_button(
            bar,
            text="Actualiser",
            command=self._refresh_audit_list,  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="right")
        self._build_audit_table_card(parent)
        self._build_audit_actions_bar(parent)
        self._build_audit_nav_bar(parent)
