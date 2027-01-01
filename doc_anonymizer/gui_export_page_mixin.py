# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écran final d'export IA (requêtes, lots) et de génération du Pack Avocat."""

import tkinter as tk
from typing import Any, Dict
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_styled_button,
    register_scalable_font,
)


class GuiExportPageMixin:
    """Construit l'écran final (Mode IA et Mode Avocat)."""

    pages: Dict[str, Any]
    controller: Any

    def _build_export_ia_batches_box(self, card_ia: tk.Frame) -> None:
        """Construit la zone d'inventaire des lots batch_XX et de sélection."""
        lot_bar = tk.Frame(card_ia, bg=UI_COLORS["card"])
        lot_bar.pack(fill="x", pady=(0, 8))
        lbl_lot = tk.Label(
            lot_bar,
            text="Lot à transmettre à l'IA :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        )
        lbl_lot.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_lot, "Segoe UI", 10, "bold")
        self.export_batch_choice_var = tk.StringVar(
            value="Aucun lot généré pour l'instant"
        )
        self.export_batch_dropdown = make_modern_dropdown(
            lot_bar,
            self.export_batch_choice_var,
            ["Aucun lot généré pour l'instant"],
            width=360,
        )
        self.export_batch_dropdown.pack(side="left", padx=(0, 8))
        make_styled_button(
            lot_bar,
            text="Ouvrir le dossier",
            command=self._open_selected_export_batch,  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            lot_bar,
            text="Copier la requête IA avec ce lot",
            command=self._copy_prompt_with_selected_batch,  # type: ignore[attr-defined]
            variant="primary",
        ).pack(side="left")

    def _build_export_ia_prompt_box(self, card_ia: tk.Frame) -> None:
        """Construit la sélection et l'aperçu du modèle de requête IA."""
        prompt_bar = tk.Frame(card_ia, bg=UI_COLORS["card"])
        prompt_bar.pack(fill="x", pady=(0, 8))
        lbl_mod = tk.Label(
            prompt_bar,
            text="Modèle de requête :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        )
        lbl_mod.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_mod, "Segoe UI", 10, "bold")
        prompt_titles = [lbl for lbl, _ in self.controller.AI_PROMPT_TEMPLATES]
        self.prompt_choice_var = tk.StringVar(value=next(iter(prompt_titles), ""))
        make_modern_dropdown(
            prompt_bar,
            self.prompt_choice_var,
            prompt_titles,
            width=360,
            command=self._on_prompt_selected,
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            prompt_bar,
            text="Copier cette requête",
            command=self._copy_selected_prompt,
            variant="primary",
        ).pack(side="left")
        self.txt_prompt_preview = tk.Text(
            card_ia,
            height=8,
            wrap="word",
            font=("Segoe UI", 10),
            bg="#ffffff",
            fg="#0f172a",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=UI_COLORS["border_strong"],
            padx=12,
            pady=10,
        )
        self.txt_prompt_preview.pack(fill="both", expand=True)
        register_scalable_font(self.txt_prompt_preview, "Segoe UI", 10, "normal")
        self._on_prompt_selected()  # type: ignore[attr-defined]

    def _build_export_lawyer_controls(self, card_law: tk.Frame) -> None:
        """Ajoute les sélecteurs et options de génération du Pack Avocat."""
        self.lawyer_filter_mode_var = tk.StringVar(value="all")
        tk.Radiobutton(
            card_law,
            text="Exporter l'intégralité des pièces du dossier",
            variable=self.lawyer_filter_mode_var,
            value="all",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        tk.Radiobutton(
            card_law,
            text="Exporter uniquement les pièces recommandées par l'IA :",
            variable=self.lawyer_filter_mode_var,
            value="ai_list",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", pady=(4, 6))
        self.txt_ai_pieces_list = tk.Text(
            card_law,
            height=6,
            wrap="word",
            font=("Consolas", 9),
            bg="#ffffff",
            fg="#0f172a",
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=UI_COLORS["border_strong"],
            padx=10,
            pady=8,
        )
        self.txt_ai_pieces_list.pack(fill="x", pady=(0, 8))
        self.lawyer_dedup_history_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            card_law,
            text="Masquer les historiques de courriels déjà présents dans le dossier",
            variable=self.lawyer_dedup_history_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w", pady=(0, 8))
        make_styled_button(
            card_law,
            text="Générer le Pack Avocat Nominatif",
            command=self._export_lawyer_pack,
            variant="success",
        ).pack(anchor="w")

    def _build_export_lawyer_panel(self, parent: Any) -> None:
        """Construit le panneau Mode Avocat (Nominatif) de l'Étape 8."""
        self.frame_export_lawyer = tk.Frame(parent, bg=UI_COLORS["bg"])
        card_law = make_card(
            self.frame_export_lawyer,
            title="Générer le Pack Avocat Nominatif (Word, CSV & Médias originaux)",
            subtitle=(
                "Chaque audio et image est copié côte à côte avec sa transcription."
            ),
            accent_color="#059669",
        )
        self._build_export_lawyer_controls(card_law)

    def _build_page_export(self) -> None:
        """Construit les panneaux d'export IA et Pack Avocat Nominatif."""
        parent = self.pages["export"]
        self.frame_export_ia = tk.Frame(parent, bg=UI_COLORS["bg"])
        card_ia = make_card(
            self.frame_export_ia,
            title="Récupérer vos fichiers anonymisés & Requêtes IA prêtes à copier",
            subtitle=(
                "1) Choisissez un dossier batch_XX calibré pour votre IA.\n"
                "2) Copiez la requête pré-remplie avec la référence du lot."
            ),
            accent_color="#2563eb",
        )
        row_ia = tk.Frame(card_ia, bg=UI_COLORS["card"])
        row_ia.pack(fill="x", pady=(0, 8))
        make_styled_button(
            row_ia,
            text="Ouvrir mes fichiers anonymisés",
            command=lambda: self._open_workspace_folder("results_dir"),
            variant="success",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            row_ia,
            text="Caviarder mes PDF...",
            command=self._redact_workspace_pdfs_ui,
            variant="secondary",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            row_ia,
            text="Passer au Mode Avocat (Nominatif) ->",
            command=lambda: self._set_workflow_mode("lawyer", navigate=True),
            variant="secondary",
        ).pack(side="right")
        self._build_export_ia_batches_box(card_ia)
        self._build_export_ia_prompt_box(card_ia)
        self._build_export_lawyer_panel(parent)
