# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écran de contrôle qualité humain des noms propres résiduels (Étape 7)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from desktop_app_kit import (
    CleanSegmentedTabs,
    UI_COLORS,
    make_card,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class GuiAuditPageMixin:
    """Construit l'interface de révision des noms propres résiduels."""

    pages: Dict[str, Any]

    def _bind_audit_tree_shortcuts(self) -> None:
        """Associe les raccourcis clavier et menus contextuels au tableau."""
        on_prev = self._open_before_after_preview  # type: ignore[attr-defined]
        on_app = self._approve_selected_audit  # type: ignore[attr-defined]
        on_exc = self._exclude_selected_audit  # type: ignore[attr-defined]
        on_rst = self._reset_selected_audit  # type: ignore[attr-defined]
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
            ("u", on_rst),
            ("U", on_rst),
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
                (f"Remettre à vérifier ({len(sel)})", on_rst),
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
            columns=("occ", "status", "candidate", "alias"),
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=5,
        )
        self.audit_tree.tag_configure(
            "masked", background="#ecfdf5", foreground="#065f46"
        )
        self.audit_tree.tag_configure(
            "ignored", background="#fef2f2", foreground="#991b1b"
        )
        for cid, lbl, w, anc in (
            ("occ", "OCC.", 65, "center"),
            ("status", "STATUT", 115, "center"),
            ("candidate", "NOM DÉTECTÉ DANS LES TEXTES", 275, "w"),
            ("alias", "REMPLACEMENT PROPOSÉ", 255, "w"),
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
        on_rst = self._reset_selected_audit  # type: ignore[attr-defined]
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
        make_modern_entry(act_row, self.audit_alias_edit_var, width=200).pack(
            side="left", padx=(0, 8)
        )
        make_styled_button(
            act_row,
            text="Valider le remplacement",
            command=on_app,
            variant="primary",
            tooltip="Enregistre la formule de remplacement (touche M).",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            act_row,
            text="Ignorer (faux positifs)",
            command=on_exc,
            variant="secondary",
            tooltip="Ignore ce terme et l'ajoute aux mots exclus (touche I).",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            act_row,
            text="À vérifier",
            command=on_rst,
            variant="secondary",
            tooltip="Remet ce terme en statut À vérifier (touche U).",
        ).pack(side="left")

    def _build_audit_nav_bar(self, parent: Any) -> None:
        """Construit la barre de navigation inférieure de l'Étape 7."""
        show_fn = self._show_page  # type: ignore[attr-defined]
        on_reanon = self._apply_audit_and_go_export  # type: ignore[attr-defined]
        on_direct = self._go_next_from_audit_direct  # type: ignore[attr-defined]
        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x")
        make_styled_button(
            nav_row,
            text="<- Retour (Traitement)",
            command=lambda: show_fn("run"),
            variant="secondary",
        ).pack(side="left")
        self.btn_audit_next_direct = make_styled_button(
            nav_row,
            text="Étape suivante ->",
            command=on_direct,
            variant="success",
            tooltip="Passe directement aux lots sans relancer l'anonymisation.",
        )
        self.btn_audit_next_direct.pack(side="right", padx=(8, 0))
        self.btn_audit_reanon = make_styled_button(
            nav_row,
            text="Ré-anonymiser les lots",
            command=on_reanon,
            variant="primary",
            tooltip="Recalcule les lots depuis les textes extraits avec vos choix.",
        )
        self.btn_audit_reanon.pack(side="right")

    def _build_audit_filter_row(self, top: tk.Frame) -> None:
        """Construit la barre d'onglets segmentés de statut à l'Étape 7."""
        row_tabs = tk.Frame(top, bg=UI_COLORS["card"])
        row_tabs.pack(fill="x", pady=(6, 0))
        lbl_f = tk.Label(
            row_tabs,
            text="Afficher :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f, "Segoe UI", 8, "bold")
        self.audit_filter_view_var = tk.StringVar(value="pending")
        tabs_opts = [
            ("À vérifier (0)", "pending"),
            ("Masqués (0)", "masked"),
            ("Ignorés (0)", "ignored"),
            ("Tous (0)", "all"),
        ]
        on_view = self._on_audit_view_changed  # type: ignore[attr-defined]
        self.tabs_audit_view = CleanSegmentedTabs(
            row_tabs,
            tabs_opts,
            self.audit_filter_view_var,
            command=lambda _v: on_view(),
        )
        self.tabs_audit_view.pack(side="left")

    def _build_page_audit(self) -> None:
        """Construit l'écran de contrôle qualité humain des noms résiduels."""
        parent = self.pages["audit"]
        top = make_card(
            parent,
            title="Contrôle qualité humain — Vérifier les noms propres restants",
            subtitle=(
                "Entrée = Avant/Après, M = Masquer, I = Ignorer, U = À vérifier"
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
        self._build_audit_filter_row(top)
        self._build_audit_table_card(parent)
        self._build_audit_actions_bar(parent)
        self._build_audit_nav_bar(parent)
