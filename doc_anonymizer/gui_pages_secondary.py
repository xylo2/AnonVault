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
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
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
        if use_ctk and ctk is not None:
            left = ctk.CTkFrame(
                grid,
                fg_color="#ffffff",
                border_width=2,
                border_color="#2563eb",
                corner_radius=14,
            )
            left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
            ctk.CTkLabel(
                left,
                text="OPTION A — PRÉ-ANALYSE PAR UNE IA",
                text_color="#2563eb",
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", padx=18, pady=(14, 0))
            ctk.CTkLabel(
                left,
                text="Mode Anonymisé (Protégé)",
                text_color="#0f172a",
                font=("Segoe UI", 14, "bold"),
            ).pack(anchor="w", padx=18, pady=(2, 8))
            ctk.CTkLabel(
                left,
                text=ia_desc,
                text_color="#334155",
                font=("Segoe UI", 10),
                justify="left",
                wraplength=310,
            ).pack(anchor="w", padx=18, pady=(0, 14))
            make_styled_button(
                left,
                text="Choisir le Mode IA (Anonymisé) ->",
                command=lambda: self._set_workflow_mode("ia", navigate=True),  # type: ignore[attr-defined]
                variant="primary",
            ).pack(anchor="w", padx=18, pady=(0, 16))
            right = ctk.CTkFrame(
                grid,
                fg_color="#ffffff",
                border_width=2,
                border_color="#059669",
                corner_radius=14,
            )
            right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
            ctk.CTkLabel(
                right,
                text="OPTION B — TRANSMETTRE À MON AVOCAT",
                text_color="#059669",
                font=("Segoe UI", 10, "bold"),
            ).pack(anchor="w", padx=18, pady=(14, 0))
            ctk.CTkLabel(
                right,
                text="Mode Nominatif (Vrais noms)",
                text_color="#0f172a",
                font=("Segoe UI", 14, "bold"),
            ).pack(anchor="w", padx=18, pady=(2, 8))
            ctk.CTkLabel(
                right,
                text=law_desc,
                text_color="#334155",
                font=("Segoe UI", 10),
                justify="left",
                wraplength=310,
            ).pack(anchor="w", padx=18, pady=(0, 14))
            make_styled_button(
                right,
                text="Choisir le Mode Avocat (Nominatif) ->",
                command=lambda: self._set_workflow_mode("lawyer", navigate=True),  # type: ignore[attr-defined]
                variant="success",
            ).pack(anchor="w", padx=18, pady=(0, 16))
        else:
            left_tk = tk.Frame(
                grid,
                bg=UI_COLORS["card"],
                highlightbackground="#2563eb",
                highlightthickness=2,
                padx=16,
                pady=14,
            )
            left_tk.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
            tk.Label(
                left_tk,
                text="OPTION A — PRÉ-ANALYSE PAR UNE IA",
                bg=UI_COLORS["card"],
                fg="#2563eb",
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            tk.Label(
                left_tk,
                text="Mode Anonymisé (Protégé)",
                bg=UI_COLORS["card"],
                fg="#0f172a",
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w", pady=(2, 6))
            tk.Label(
                left_tk,
                text=ia_desc,
                bg=UI_COLORS["card"],
                fg="#334155",
                font=("Segoe UI", 9),
                justify="left",
            ).pack(anchor="w", pady=(0, 12))
            make_styled_button(
                left_tk,
                text="Choisir le Mode IA (Anonymisé) ->",
                command=lambda: self._set_workflow_mode("ia", navigate=True),  # type: ignore[attr-defined]
                variant="primary",
            ).pack(anchor="w")
            right_tk = tk.Frame(
                grid,
                bg=UI_COLORS["card"],
                highlightbackground="#059669",
                highlightthickness=2,
                padx=16,
                pady=14,
            )
            right_tk.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
            tk.Label(
                right_tk,
                text="OPTION B — TRANSMETTRE À MON AVOCAT",
                bg=UI_COLORS["card"],
                fg="#059669",
                font=("Segoe UI", 9, "bold"),
            ).pack(anchor="w")
            tk.Label(
                right_tk,
                text="Mode Nominatif (Vrais noms)",
                bg=UI_COLORS["card"],
                fg="#0f172a",
                font=("Segoe UI", 12, "bold"),
            ).pack(anchor="w", pady=(2, 6))
            tk.Label(
                right_tk,
                text=law_desc,
                bg=UI_COLORS["card"],
                fg="#334155",
                font=("Segoe UI", 9),
                justify="left",
            ).pack(anchor="w", pady=(0, 12))
            make_styled_button(
                right_tk,
                text="Choisir le Mode Avocat (Nominatif) ->",
                command=lambda: self._set_workflow_mode("lawyer", navigate=True),  # type: ignore[attr-defined]
                variant="success",
            ).pack(anchor="w")
        nav_mode = tk.Frame(parent, bg=UI_COLORS["bg"])
        nav_mode.pack(fill="x", pady=(2, 0))
        make_styled_button(
            nav_mode,
            text="<- Retour (Messageries & Chats)",
            command=lambda: self._show_page("chats"),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")

    def _build_run_action_rows(self, card: tk.Frame) -> None:
        """Construit les boutons d'action sur 2 lignes pour éviter tout débordement."""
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
            command=self._stop_current_job,
            variant="secondary",  # type: ignore[attr-defined]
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
            ),  # fmt: skip
        )
        self.btn_reset_processing.pack(side="left", padx=(0, 8))
        make_styled_button(
            row_sec,
            text="Journal technique",
            command=self._toggle_log_panel,  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")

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
