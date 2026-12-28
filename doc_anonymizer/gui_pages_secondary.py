# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écrans secondaires : doublons, objectif (5), traitement (6) et relais."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_audit_page import GuiAuditPageMixin
from doc_anonymizer.gui_deanon_page_mixin import GuiDeanonPageMixin
from doc_anonymizer.gui_dossier_builder_page import GuiDossierBuilderPageMixin
from doc_anonymizer.gui_duplicates_page import GuiDuplicatesPageMixin
from doc_anonymizer.gui_export_page_mixin import GuiExportPageMixin
from doc_anonymizer.gui_mode_cards_helper import (
    build_ctk_mode_card,
    build_tk_mode_card,
)
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
    make_modern_dropdown,
    make_stat_tile,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class GuiSecondaryPagesMixin(
    GuiDuplicatesPageMixin,
    GuiAuditPageMixin,
    GuiExportPageMixin,
    GuiDeanonPageMixin,
    GuiDossierBuilderPageMixin,
):
    """
    Écrans doublons, mode, traitement, audit, export, désanonymisation et dossier IA.
    """

    BATCH_PRESET_TOKENS: Dict[str, int] = {
        "Lot léger (~25 000 tokens — idéal IA gratuites)": 25000,
        "Lot standard (~60 000 tokens — recommandé)": 60000,
        "Grand contexte (~150 000 tokens — Gemini Pro / Claude)": 150000,
    }

    pages: Dict[str, Any]
    controller: Any

    def _build_page_mode(self) -> None:
        """Construit l'écran de choix entre Mode IA (anonymisé) et Mode Avocat."""
        use_ctk = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        parent = self.pages["mode"]
        grid = tk.Frame(parent, bg=UI_COLORS["bg"])
        grid.pack(fill="both", expand=True, pady=(0, 8))
        grid.columnconfigure(0, weight=1, uniform="mode")
        grid.columnconfigure(1, weight=1, uniform="mode")
        ia_desc: str = (
            "• Masque identités, téléphones, e-mails, NIR et IBAN.\n"
            "• Audit humain Avant/Après inclus.\n"
            "• Désanonymisation automatique du retour de l'IA."
        )
        law_desc: str = (
            "• Conserve tous les vrais noms, dates et lieux.\n"
            "• OCR sur les images + transcription des audios.\n"
            "• Génère un recueil chronologique numéroté."
        )
        builder = build_ctk_mode_card if use_ctk else build_tk_mode_card
        builder(
            grid,
            0,
            (0, 8),
            "#2563eb",
            "OPTION A — PRÉ-ANALYSE PAR UNE IA",
            "Mode Anonymisé (Protégé)",
            ia_desc,
            "Choisir le Mode IA (Anonymisé) ->",
            "primary",
            lambda: self._set_workflow_mode("ia", navigate=True),  # type: ignore[attr-defined]
        )
        builder(
            grid,
            1,
            (8, 0),
            "#059669",
            "OPTION B — TRANSMETTRE À MON AVOCAT",
            "Mode Nominatif (Vrais noms)",
            law_desc,
            "Choisir le Mode Avocat (Nominatif) ->",
            "success",
            lambda: self._set_workflow_mode("lawyer", navigate=True),  # type: ignore[attr-defined]
        )
        nav_mode = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_mode.pack(fill="x", pady=(2, 0))
        btn_back = make_styled_button(
            nav_mode,
            text="<- Retour (Messageries & Chats)",
            command=lambda: self._show_page("chats"),  # type: ignore[attr-defined]
            variant="secondary",
        )
        btn_back.pack(side="left")

    def _build_batch_preset_row(self, card: tk.Frame) -> None:
        """Construit le menu de choix rapide du volume de lot IA à l'Étape 6."""
        self.row_batch_preset = tk.Frame(card, bg=UI_COLORS["card"])
        self.row_batch_preset.pack(fill="x", pady=(0, 8))
        lbl_preset = tk.Label(
            self.row_batch_preset,
            text="Taille maximale d'un lot IA :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        )
        lbl_preset.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_preset, "Segoe UI", 9, "bold")
        preset_labels = list(self.BATCH_PRESET_TOKENS.keys())
        self.batch_preset_var = tk.StringVar(value=preset_labels[1])
        dd = make_modern_dropdown(
            self.row_batch_preset,
            self.batch_preset_var,
            preset_labels,
            width=410,
            command=self._on_batch_preset_selected,  # type: ignore[attr-defined]
        )
        dd.pack(side="left")

    def _build_run_action_rows(self, card: tk.Frame) -> None:
        """Construit les contrôles de gabarit IA et les boutons d'action."""
        self._build_batch_preset_row(card)
        row_main = tk.Frame(card, bg=UI_COLORS["card"])
        row_main.pack(fill="x", pady=(0, 6))
        self.btn_main_run = make_styled_button(
            row_main,
            text="Lancer l'extraction et l'anonymisation",
            command=self._start_primary_workflow_job,  # type: ignore[attr-defined]
            variant="primary",
        )
        self.btn_main_run.pack(side="left", padx=(0, 8))
        self.btn_stop = make_styled_button(
            row_main,
            text="Arrêter",
            command=self._stop_current_job,  # type: ignore[attr-defined]
            variant="secondary",
        )
        self.btn_stop.pack(side="left")
        row_sec = tk.Frame(card, bg=UI_COLORS["card"])
        row_sec.pack(fill="x", pady=(0, 8))
        self.btn_fast_reanon = make_styled_button(
            row_sec,
            text="Ré-anonymiser uniquement",
            command=lambda: self._start_job("reset_anonymize_only"),  # type: ignore[attr-defined]
            variant="secondary",
        )
        self.btn_fast_reanon.pack(side="left", padx=(0, 8))
        self.btn_reset_processing = make_styled_button(
            row_sec,
            text="Réinitialiser le traitement...",
            command=self._confirm_and_reset_processing,  # type: ignore[attr-defined]
            variant="danger_soft",
            tooltip=(
                "Supprime les textes extraits, lots anonymisés et caches techniques en"
                " conservant vos réglages et contacts."
            ),
        )
        self.btn_reset_processing.pack(side="left", padx=(0, 8))
        btn_log = make_styled_button(
            row_sec,
            text="Journal technique",
            command=self._toggle_log_panel,  # type: ignore[attr-defined]
            variant="secondary",
        )
        btn_log.pack(side="left")

    def _build_run_stats_grid(self, parent: tk.Frame) -> None:
        """Construit la grille des 5 compteurs temps réel de l'Étape 6."""
        tiles_grid = tk.Frame(parent, bg=UI_COLORS["bg"])
        tiles_grid.pack(fill="x", pady=(0, 10))
        for i in range(5):
            tiles_grid.columnconfigure(i, weight=1, uniform="stats")
        keys = ("docs", "names", "coords", "ids", "locs")
        self.stat_vars = {k: tk.StringVar(value="0") for k in keys}
        tiles_meta = [
            ("docs", "Documents traités", "#1d4ed8", "#eff6ff"),
            ("names", "Identités protégées", "#047857", "#ecfdf5"),
            ("coords", "Tél. / E-mails", "#6d28d9", "#f5f3ff"),
            ("ids", "NIR / IBAN / Réf.", "#b45309", "#fffbeb"),
            ("locs", "Lieux / Dates", "#0f766e", "#f0fdfa"),
        ]
        for idx, (k, lbl, acc, bg_c) in enumerate(tiles_meta):
            tile = make_stat_tile(tiles_grid, self.stat_vars[k], lbl, acc, bg_c)
            tile.grid(
                row=0,
                column=idx,
                sticky="nsew",
                padx=(0 if idx == 0 else 3, 0 if idx == 4 else 3),
            )

    def _build_page_run(self) -> None:
        """Construit l'écran de lancement et de suivi du traitement."""
        parent = self.pages["run"]
        card = make_card(
            parent,
            title="Lancer le traitement et suivre la protection en temps réel",
            subtitle="Cliquez sur le bouton principal. Les compteurs évoluent en direct.",
            accent_color="#2563eb",
        )
        self._build_run_action_rows(card)
        self.run_progress_label_var = tk.StringVar(value="Prêt à démarrer (0 %).")
        self.lbl_run_progress = tk.Label(
            card,
            textvariable=self.run_progress_label_var,
            bg=UI_COLORS["card"],
            fg="#1e40af",
            font=("Segoe UI", scaled_size(10), "bold"),
            anchor="w",
            justify="left",
            wraplength=680,
        )
        self.lbl_run_progress.pack(anchor="w", fill="x", pady=(0, 6))
        register_scalable_font(self.lbl_run_progress, "Segoe UI", 10, "bold")
        card.bind(
            "<Configure>",
            lambda e: (
                self.lbl_run_progress.configure(wraplength=max(280, e.width - 40))
                if getattr(e, "width", 0) > 100
                else None
            ),
            add="+",
        )
        self.progress = ttk.Progressbar(
            card, mode="determinate", maximum=100.0, value=0.0
        )
        self.progress.pack(fill="x", pady=(0, 10))
        self.dash_zip_var = tk.StringVar(value="")
        self.lbl_dash_zip = tk.Label(
            card,
            textvariable=self.dash_zip_var,
            bg=UI_COLORS["warning_bg"],
            fg=UI_COLORS["warning_fg"],
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=8,
            justify="left",
            wraplength=680,
        )
        self.btn_review_discovered = make_styled_button(
            card,
            text="Revoir les 0 contacts découverts ->",
            command=self._open_discovered_contacts_review,  # type: ignore[attr-defined]
            variant="secondary",
        )
        self._build_run_stats_grid(parent)
        self.log_text = tk.Text(
            parent,
            height=7,
            bg=UI_COLORS["log_bg"],
            fg=UI_COLORS["log_fg"],
            font=("Consolas", 9),
            state="disabled",
            relief="flat",
            padx=10,
            pady=8,
        )
        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(4, 0))
        make_styled_button(
            nav_row,
            text="<- Retour (Choisir l'objectif)",
            command=lambda: self._show_page("mode"),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")
        self.btn_after_run_next = make_styled_button(
            nav_row,
            text="Étape suivante ->",
            command=self._go_to_step_after_run,  # type: ignore[attr-defined]
            variant="primary",
        )
        self.btn_after_run_next.pack(side="right")
