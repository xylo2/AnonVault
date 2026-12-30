# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction de la mise en page générale et des écrans 0 et 1."""

import tkinter as tk
from typing import Any, Dict
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_contacts_export_page import GuiContactsExportPageMixin
from doc_anonymizer.gui_gate_documents_pages import (
    build_gate_license_card,
    build_gate_workspace_card,
    build_page_gate,
    configure_links_tree,
)
from doc_anonymizer.gui_gate_mixin import GuiGateMixin
from doc_anonymizer.gui_loading_banner import create_loading_banner
from doc_anonymizer.gui_pages_filters import GuiPagesFiltersMixin
from doc_anonymizer.gui_pages_secondary import GuiSecondaryPagesMixin
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class GuiPagesMixin(
    GuiGateMixin,
    GuiPagesFiltersMixin,
    GuiContactsExportPageMixin,
    GuiSecondaryPagesMixin,
):
    """Assemblage des écrans du parcours guidé (0 à 8 + exports)."""

    pages: Dict[str, Any]
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    _on_close_requested: Any

    def _build_gate_license_card(self, page: Any) -> None:
        """Délègue la carte d'avertissement et de licence GPL v3."""
        build_gate_license_card(page)

    def _build_gate_workspace_card(self, page: Any) -> None:
        """Délègue la carte de sélection ou création du dossier."""
        build_gate_workspace_card(self, page)

    def _build_page_gate(self) -> None:
        """Délègue la construction de l'écran d'accueil."""
        build_page_gate(self)

    def _configure_links_tree(self, box: tk.Frame) -> None:
        """Délègue la configuration du tableau des pièces liées."""
        configure_links_tree(self, box)

    def _build_documents_toolbar(self, card: tk.Frame) -> None:
        """Construit les boutons d'ajout, retrait et ouverture."""
        btn_row = tk.Frame(card, bg=UI_COLORS["card"])
        btn_row.pack(fill="x", pady=(0, 6))
        make_styled_button(
            btn_row,
            text="Ajouter des fichiers...",
            command=self._link_external_files,  # type: ignore[attr-defined]
            variant="primary",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            btn_row,
            text="Ajouter un dossier...",
            command=self._link_external_folder,  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            btn_row,
            text="Retirer la sélection",
            command=self._remove_selected_linked_source,  # type: ignore[attr-defined]
            variant="danger_soft",
        ).pack(side="left", padx=(0, 6))
        make_styled_button(
            btn_row,
            text="Ouvrir le dossier",
            command=lambda: self._open_workspace_folder(  # type: ignore[attr-defined]
                "sources_dir"
            ),
            variant="secondary",
        ).pack(side="right")

    def _build_documents_nav_bar(self, page: Any, use_ctk: bool) -> None:
        """Construit la barre de navigation inférieure de l'étape 1."""
        nav = tk.Frame(page, bg=UI_COLORS["bg"])
        nav.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav,
            text="<- Changer de dossier",
            command=lambda: self._show_page("gate"),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")
        next_lbl: str = "Étape suivante : Carnets & Contacts ->"
        if use_ctk and ctk is not None:
            btn_next = ctk.CTkButton(
                nav,
                text=next_lbl,
                command=self._advance_from_documents,  # type: ignore[attr-defined]
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=38,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(btn_next, "Segoe UI", 11, "bold")
            btn_next.pack(side="right")
        else:
            make_styled_button(
                nav,
                text=next_lbl,
                command=self._advance_from_documents,  # type: ignore[attr-defined]
                variant="primary",
            ).pack(side="right")

    def _build_page_documents(self) -> None:
        """Construit l'écran 1 : Dépôt des pièces à analyser."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["documents"]
        card = make_card(
            page,
            title="Rassembler vos pièces (documents, PDF, photos, audios, SMS)",
            subtitle="Lecture seule : vos originaux ne sont jamais modifiés.",
            accent_color=UI_COLORS["primary"],
        )
        self._build_documents_toolbar(card)
        self.docs_summary_var = tk.StringVar(
            value="Aucune pièce ajoutée pour le moment."
        )
        lbl_ds = tk.Label(
            card,
            textvariable=self.docs_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_ds.pack(anchor="w", pady=(0, 4))
        register_scalable_font(lbl_ds, "Segoe UI", 9, "bold")
        (
            self.step1_loading_box,
            self.step1_loading_text_var,
            self.step1_loading_pbar,
        ) = create_loading_banner(card, "Analyse et classement des pièces déposées...")
        self.zip_warning_var = tk.StringVar(value="")
        self.lbl_zip_warn = tk.Label(
            card,
            textvariable=self.zip_warning_var,
            bg=UI_COLORS["warning_bg"],
            fg=UI_COLORS["warning_fg"],
            font=("Segoe UI", scaled_size(9), "bold"),
            padx=10,
            pady=6,
            justify="left",
            wraplength=700,
        )
        box = tk.Frame(
            card,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
        )
        self.docs_links_box = box
        box.pack(fill="both", expand=True, pady=(2, 0))
        self._configure_links_tree(box)
        self._build_documents_nav_bar(page, use_ctk)

    def _build_layout(self) -> None:
        """Construit la barre latérale fixe et la zone principale."""
        from doc_anonymizer.gui_shell_builder import build_app_shell

        build_app_shell(self)
