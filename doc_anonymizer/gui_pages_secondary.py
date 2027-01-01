# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écrans secondaires : doublons, objectif (5), traitement (6) et relais."""

import tkinter as tk
from typing import Any, Dict
import desktop_app_kit as _gw
from desktop_app_kit import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
    make_modern_dropdown,
    make_stat_tile,
    make_styled_button,
    register_scalable_font,
)
from doc_anonymizer.gui_audit_page import GuiAuditPageMixin
from doc_anonymizer.gui_batch_preset_mixin import GuiBatchPresetMixin
from doc_anonymizer.gui_batch_summary_helper import build_batch_summary_panel
from doc_anonymizer.gui_deanon_page_mixin import GuiDeanonPageMixin
from doc_anonymizer.gui_dossier_builder_page import GuiDossierBuilderPageMixin
from doc_anonymizer.gui_duplicates_page import GuiDuplicatesPageMixin
from doc_anonymizer.gui_export_page_mixin import GuiExportPageMixin
from doc_anonymizer.gui_mode_cards_helper import (
    build_ctk_mode_card,
    build_tk_mode_card,
)
from doc_anonymizer.gui_run_page_builder import build_run_progress_panel


class GuiSecondaryPagesMixin(
    GuiDuplicatesPageMixin,
    GuiAuditPageMixin,
    GuiExportPageMixin,
    GuiDeanonPageMixin,
    GuiDossierBuilderPageMixin,
):
    """Écrans doublons, mode, traitement, audit, export et désanonymisation."""

    BATCH_PRESET_TOKENS: Dict[str, int] = GuiBatchPresetMixin.BATCH_PRESET_TOKENS
    FILES_PER_FOLDER_OPTIONS: Dict[str, int] = (
        GuiBatchPresetMixin.FILES_PER_FOLDER_OPTIONS
    )

    pages: Dict[str, Any]
    controller: Any

    def _build_page_mode(self) -> None:
        """Construit l'écran de choix entre Mode IA (anonymisé) et Mode Avocat."""
        me: Any = self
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
            lambda: me._set_workflow_mode("ia", navigate=True),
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
            lambda: me._set_workflow_mode("lawyer", navigate=True),
        )
        nav_mode = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_mode.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_mode,
            text="<- Retour (Messageries & Chats)",
            command=lambda: me._show_page("chats"),
            variant="secondary",
        ).pack(side="left")

    def _build_batch_preset_row(self, card: tk.Frame) -> None:
        """Construit les sélecteurs de volume et de fichiers max par lot IA."""
        me: Any = self
        self.row_batch_preset = tk.Frame(card, bg=UI_COLORS["card"])
        self.row_batch_preset.pack(fill="x", pady=(0, 8))
        lbl_preset = tk.Label(
            self.row_batch_preset,
            text="Taille max d'un lot :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        )
        lbl_preset.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_preset, "Segoe UI", 9, "bold")
        preset_labels = list(self.BATCH_PRESET_TOKENS.keys())
        self.batch_preset_var = tk.StringVar(value=preset_labels[1])
        make_modern_dropdown(
            self.row_batch_preset,
            self.batch_preset_var,
            preset_labels,
            width=335,
            command=me._on_batch_preset_selected,
        ).pack(side="left", padx=(0, 12))
        lbl_files = tk.Label(
            self.row_batch_preset,
            text="Fichiers max par dossier :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        )
        lbl_files.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_files, "Segoe UI", 9, "bold")
        files_opts = list(self.FILES_PER_FOLDER_OPTIONS.keys())
        self.files_per_folder_var = tk.StringVar(value="10")
        make_modern_dropdown(
            self.row_batch_preset,
            self.files_per_folder_var,
            files_opts,
            width=105,
            command=me._on_files_per_folder_selected,
        ).pack(side="left")

    def _build_run_action_rows(self, card: tk.Frame) -> None:
        """Construit les contrôles de gabarit IA et les boutons d'action."""
        me: Any = self
        self._build_batch_preset_row(card)
        row_main = tk.Frame(card, bg=UI_COLORS["card"])
        row_main.pack(fill="x", pady=(0, 6))
        self.btn_main_run = make_styled_button(
            row_main,
            text="Lancer l'extraction et l'anonymisation",
            command=me._start_primary_workflow_job,
            variant="primary",
        )
        self.btn_main_run.pack(side="left", padx=(0, 8))
        self.btn_stop = make_styled_button(
            row_main, text="Arrêter", command=me._stop_current_job, variant="secondary"
        )
        self.btn_stop.pack(side="left")
        row_sec = tk.Frame(card, bg=UI_COLORS["card"])
        row_sec.pack(fill="x", pady=(0, 8))
        self.btn_fast_reanon = make_styled_button(
            row_sec,
            text="Ré-anonymiser uniquement",
            command=lambda: me._start_job("reset_anonymize_only"),
            variant="secondary",
        )
        self.btn_fast_reanon.pack(side="left", padx=(0, 8))
        self.btn_reset_processing = make_styled_button(
            row_sec,
            text="Réinitialiser le traitement...",
            command=me._confirm_and_reset_processing,
            variant="danger_soft",
            tooltip="Supprime sorties et caches en conservant réglages et contacts.",
        )
        self.btn_reset_processing.pack(side="left", padx=(0, 8))
        make_styled_button(
            row_sec,
            text="Journal technique",
            command=me._toggle_log_panel,
            variant="secondary",
        ).pack(side="left")

    def _build_run_stats_grid(self, parent: tk.Frame) -> None:
        """Construit la grille des 5 compteurs temps réel de l'Étape 6."""
        tiles_grid = tk.Frame(parent, bg=UI_COLORS["bg"])
        tiles_grid.pack(fill="x", pady=(0, 10))
        for i in range(5):
            tiles_grid.columnconfigure(i, weight=1, uniform="stats")
        self.stat_vars = {
            k: tk.StringVar(value="0")
            for k in ("docs", "names", "coords", "ids", "locs")
        }
        tiles_meta = (
            ("docs", "Documents traités", "#1d4ed8", "#eff6ff"),
            ("names", "Identités protégées", "#047857", "#ecfdf5"),
            ("coords", "Tél. / E-mails", "#6d28d9", "#f5f3ff"),
            ("ids", "NIR / IBAN / Réf.", "#b45309", "#fffbeb"),
            ("locs", "Lieux / Dates", "#0f766e", "#f0fdfa"),
        )
        for idx, (k, lbl, acc, bg_c) in enumerate(tiles_meta):
            pad = (0 if idx == 0 else 3, 0 if idx == 4 else 3)
            make_stat_tile(tiles_grid, self.stat_vars[k], lbl, acc, bg_c).grid(
                row=0, column=idx, sticky="nsew", padx=pad
            )

    def _build_run_bottom_nav(self, parent: tk.Frame) -> None:
        """Construit la barre de navigation inférieure de l'Étape 6."""
        me: Any = self
        nav_row = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_row.pack(fill="x", pady=(4, 0))
        make_styled_button(
            nav_row,
            text="<- Retour (Choisir l'objectif)",
            command=lambda: me._show_page("mode"),
            variant="secondary",
        ).pack(side="left")
        self.btn_after_run_next = make_styled_button(
            nav_row,
            text="Étape suivante ->",
            command=me._go_to_step_after_run,
            variant="primary",
        )
        self.btn_after_run_next.pack(side="right")

    def _build_page_run(self) -> None:
        """Construit l'écran de lancement et de suivi du traitement."""
        me: Any = self
        parent = self.pages["run"]
        card = make_card(
            parent,
            title="Lancer le traitement et suivre la protection en temps réel",
            subtitle="Cliquez sur le bouton principal. Les compteurs évoluent en direct.",
            accent_color="#2563eb",
        )
        self._build_run_action_rows(card)
        build_run_progress_panel(self, card)
        build_batch_summary_panel(self, card)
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
            command=me._open_discovered_contacts_review,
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
        self._build_run_bottom_nav(parent)
