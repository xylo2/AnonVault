# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écrans d'accueil, dépôt des pièces et structure de la barre latérale."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Dict
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_contacts_export_page import GuiContactsExportPageMixin
from doc_anonymizer.gui_gate_mixin import GuiGateMixin
from doc_anonymizer.gui_pages_filters import GuiPagesFiltersMixin
from doc_anonymizer.gui_pages_secondary import GuiSecondaryPagesMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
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
    """Construit les écrans d'accueil et de dépôt des pièces."""

    pages: Dict[str, Any]
    gate_action_var: tk.StringVar
    gate_existing_var: tk.StringVar
    gate_new_name_var: tk.StringVar
    docs_summary_var: tk.StringVar
    zip_warning_var: tk.StringVar

    def _build_gate_license_card(self, page: Any) -> None:
        """Construit la carte d'avertissement et de licence GPL v3."""
        card_lic = make_card(
            page,
            title="Engagement de vigilance humaine & Licence (GNU GPL v3)",
            subtitle="Logiciel libre et gratuit (GNU GPL v3.0 — sans garantie).",
            accent_color="#d97706",
        )
        msg_warn: str = (
            "ATTENTION — RELECTURE HUMAINE OBLIGATOIRE AVANT TOUT ENVOI :\n"
            "Cet outil automatise la préparation et le masquage des données "
            "personnelles, mais aucune détection automatique n'est infaillible "
            "(fautes de frappe, écriture manuscrite, pièces scannées). "
            "Vous devez impérativement relire l'intégralité des fichiers générés "
            "avant de les transmettre à une IA ou à un tiers. L'auteur décline "
            "toute responsabilité en cas de divulgation résiduelle."
        )
        banner = tk.Frame(
            card_lic,
            bg="#fffbeb",
            highlightbackground="#f59e0b",
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        banner.pack(fill="x", pady=(2, 0))
        lbl_b = tk.Label(
            banner,
            text=msg_warn,
            bg="#fffbeb",
            fg="#78350f",
            font=("Segoe UI", scaled_size(9)),
            justify="left",
            anchor="w",
            wraplength=740,
        )
        lbl_b.pack(anchor="w", fill="x")
        register_scalable_font(lbl_b, "Segoe UI", 9, "normal")
        card_lic.bind(
            "<Configure>",
            lambda e, lbl=lbl_b: (
                lbl.configure(wraplength=max(320, e.width - 56))
                if getattr(e, "width", 0) > 120
                else None
            ),
        )

    def _build_gate_workspace_card(self, page: Any) -> None:
        """Construit la carte de sélection ou création du dossier de travail."""
        card_ws = make_card(
            page,
            title="Choix obligatoire du dossier de travail (affaire isolée)",
            subtitle="Chaque affaire possède son espace isolé sous dossiers/<nom>/.",
            accent_color=UI_COLORS["primary"],
        )
        self.gate_action_var = tk.StringVar(value="create")
        self.seg_gate_action = tk.Frame(
            card_ws, bg=UI_COLORS["tab_rail"], padx=3, pady=3
        )
        f_tab = ("Segoe UI", scaled_size(9), "bold")
        self.btn_tab_open = tk.Button(
            self.seg_gate_action,
            text="Ouvrir un dossier existant",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            font=f_tab,
            command=lambda: self._on_gate_segment_changed("open"),  # type: ignore[attr-defined]
        )
        self.btn_tab_open.pack(side="left", padx=(0, 3))
        register_scalable_font(self.btn_tab_open, "Segoe UI", 9, "bold")
        self.btn_tab_create = tk.Button(
            self.seg_gate_action,
            text="Créer un nouveau dossier",
            relief="flat",
            bd=0,
            padx=12,
            pady=5,
            cursor="hand2",
            font=f_tab,
            command=lambda: self._on_gate_segment_changed("create"),  # type: ignore[attr-defined]
        )
        self.btn_tab_create.pack(side="left")
        register_scalable_font(self.btn_tab_create, "Segoe UI", 9, "bold")
        self.frame_gate_existing = tk.Frame(card_ws, bg=UI_COLORS["card"])
        lbl_ex = tk.Label(
            self.frame_gate_existing,
            text="Dossier existant à ouvrir :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=f_tab,
        )
        lbl_ex.pack(anchor="w", pady=(0, 4))
        register_scalable_font(lbl_ex, "Segoe UI", 9, "bold")
        self.gate_existing_var = tk.StringVar()
        self.combo_gate_ws = make_modern_dropdown(
            self.frame_gate_existing,
            self.gate_existing_var,
            [],
            width=340,
        )
        self.combo_gate_ws.pack(anchor="w")
        self.frame_gate_create = tk.Frame(card_ws, bg=UI_COLORS["card"])
        lbl_nw = tk.Label(
            self.frame_gate_create,
            text="Nom du nouveau dossier (obligatoire) :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=f_tab,
        )
        lbl_nw.pack(anchor="w", pady=(0, 4))
        register_scalable_font(lbl_nw, "Segoe UI", 9, "bold")
        self.gate_new_name_var = tk.StringVar()
        self.entry_gate_new = make_modern_entry(
            self.frame_gate_create,
            textvariable=self.gate_new_name_var,
            width=360,
            placeholder="Ex: Prudhommes_2026 ou Famille_JAF",
        )
        self.ent_gate_new = self.entry_gate_new
        self.entry_gate_new.pack(anchor="w")
        self.entry_gate_new.bind(
            "<Return>",
            lambda _e: self._confirm_gate_and_workspace(),  # type: ignore[attr-defined]
        )

    def _build_page_gate(self) -> None:
        """Construit l'écran d'accueil et d'engagement de vigilance humaine."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["gate"]
        self._build_gate_license_card(page)
        self._build_gate_workspace_card(page)
        actions = tk.Frame(page, bg=UI_COLORS["bg"])
        actions.pack(fill="x", pady=(6, 0))
        make_styled_button(
            actions,
            text="Je refuse et je quitte l'application",
            command=self._on_close_requested,
            variant="danger_soft",  # type: ignore[attr-defined]
        ).pack(side="left")
        lbl_ok: str = "J'ai compris, je relirai les fichiers — Continuer ->"
        if use_ctk and ctk is not None:
            self.btn_accept_gate = ctk.CTkButton(
                actions,
                text=lbl_ok,
                command=self._confirm_gate_and_workspace,  # type: ignore[attr-defined]
                fg_color=UI_COLORS["success"],
                hover_color=UI_COLORS["success_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(self.btn_accept_gate, "Segoe UI", 11, "bold")
            self.btn_accept_gate.pack(side="right")
        else:
            self.btn_accept_gate = make_styled_button(
                actions,
                text=lbl_ok,
                command=self._confirm_gate_and_workspace,  # type: ignore[attr-defined]
                variant="success",
            )
            self.btn_accept_gate.pack(side="right")

    def _configure_links_tree(self, box: tk.Frame) -> None:
        """Initialise le tableau des pièces et ses raccourcis clavier/souris."""
        self.links_tree = ttk.Treeview(
            box,
            columns=("type", "storage", "name", "path"),
            show="headings",
            selectmode="extended",
            style="Modern.Treeview",
            height=7,
        )
        cols = (
            ("type", "TYPE", 85, "center"),
            ("storage", "SUPPORT", 95, "center"),
            ("name", "FICHIER OU DOSSIER", 175, "w"),
            ("path", "EMPLACEMENT SOURCE", 230, "w"),
        )
        for cid, lbl, w, anc in cols:
            self.links_tree.heading(cid, text=lbl)
            self.links_tree.column(cid, width=w, anchor=anc)  # type: ignore[arg-type]
        sb = ttk.Scrollbar(box, orient="vertical", command=self.links_tree.yview)
        self.links_tree.configure(yscrollcommand=sb.set)
        self.links_tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.enable_selection_checkboxes(self.links_tree)
        on_prev = self._preview_selected_linked_source  # type: ignore[attr-defined]
        on_rem = lambda _e: self._remove_selected_linked_source()  # type: ignore[attr-defined]
        self.links_tree.bind("<Double-1>", on_prev)
        self.links_tree.bind("<Return>", on_prev)
        self.links_tree.bind("<Delete>", on_rem)
        self.links_tree.bind("<Control-a>", self._select_all_linked_sources)  # type: ignore[attr-defined]
        self.links_tree.bind("<Control-A>", self._select_all_linked_sources)  # type: ignore[attr-defined]
        TreeviewTableHelper.bind_row_context_menu(
            self.links_tree,
            lambda sel: [
                ("Aperçu rapide (20 lignes)", on_prev),
                (
                    f"Retirer la sélection ({len(sel)})",
                    self._remove_selected_linked_source,
                ),  # type: ignore[attr-defined]
            ],
        )

    def _build_page_documents(self) -> None:
        """Construit l'écran de dépôt et référencement des pièces."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["documents"]
        sub: str = (
            "Double-clic ou Entrée : aperçu rapide (20 lignes). "
            "Glissez-déposez fichiers ou dossiers."
        )
        card = make_card(
            page,
            title="Déposer ou référencer vos pièces (lecture seule sans copie)",
            subtitle=sub,
            accent_color=UI_COLORS["primary"],
        )
        btn_row = tk.Frame(card, bg=UI_COLORS["card"])
        btn_row.pack(fill="x", pady=(0, 6))
        make_styled_button(
            btn_row,
            text="Ajouter des fichiers...",
            command=self._link_external_files,
            variant="primary",
        ).pack(side="left", padx=(0, 6))  # type: ignore[attr-defined]
        make_styled_button(
            btn_row,
            text="Ajouter un dossier...",
            command=self._link_external_folder,
            variant="secondary",
        ).pack(side="left", padx=(0, 6))  # type: ignore[attr-defined]
        make_styled_button(
            btn_row,
            text="Retirer la sélection",
            command=self._remove_selected_linked_source,
            variant="danger_soft",
        ).pack(side="left", padx=(0, 6))  # type: ignore[attr-defined]
        make_styled_button(
            btn_row,
            text="Ouvrir le dossier",
            command=lambda: self._open_workspace_folder("sources_dir"),
            variant="secondary",
        ).pack(side="right")  # type: ignore[attr-defined]
        self.docs_summary_var = tk.StringVar(
            value="Aucune pièce ajoutée pour le moment."
        )
        lbl_d = tk.Label(
            card,
            textvariable=self.docs_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_d.pack(anchor="w", pady=(0, 4))
        register_scalable_font(lbl_d, "Segoe UI", 9, "bold")
        self.zip_warning_var = tk.StringVar(value="")
        self.lbl_zip_warning = tk.Label(
            card,
            textvariable=self.zip_warning_var,
            bg=UI_COLORS["warning_bg"],
            fg=UI_COLORS["warning_fg"],
            font=("Segoe UI", scaled_size(8), "bold"),
            padx=10,
            pady=5,
            anchor="w",
            justify="left",
        )
        box = tk.Frame(
            card,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
        )
        box.pack(fill="both", expand=True, pady=(2, 0))
        self._configure_links_tree(box)
        nav = tk.Frame(page, bg=UI_COLORS["bg"])
        nav.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav,
            text="<- Changer de dossier",
            command=lambda: self._show_page("gate"),
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        next_lbl: str = "Étape suivante : Carnets & Contacts ->"
        if use_ctk and ctk is not None:
            btn_next = ctk.CTkButton(
                nav,
                text=next_lbl,
                command=self._advance_from_documents,
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=38,
                font=("Segoe UI", scaled_size(11), "bold"),
            )  # type: ignore[attr-defined]
            register_scalable_font(btn_next, "Segoe UI", 11, "bold")
            btn_next.pack(side="right")
        else:
            make_styled_button(
                nav,
                text=next_lbl,
                command=self._advance_from_documents,
                variant="primary",
            ).pack(side="right")  # type: ignore[attr-defined]

    def _build_header_zoom_controls(self, header: tk.Frame) -> None:
        """Construit les boutons visibles A-, 100 % et A+ à droite de l'en-tête."""
        zoom_bar = tk.Frame(header, bg=UI_COLORS["card"])
        zoom_bar.pack(side="right", padx=(12, 0))
        init_pct: str = (
            f"{int(round(float(getattr(_gw, 'UI_FONT_SCALE', 1.0)) * 100))} %"
        )
        self.zoom_pct_var = tk.StringVar(value=init_pct)
        self.btn_zoom_out = make_styled_button(
            zoom_bar,
            text="A-",
            command=lambda: self._adjust_font_scale(-0.1),
            variant="secondary",
            tooltip="Réduire la taille du texte (Ctrl + -)",
        )  # type: ignore[attr-defined]
        self.btn_zoom_reset = make_styled_button(
            zoom_bar,
            text=init_pct,
            command=self._reset_font_scale,
            variant="secondary",
            tooltip="Rétablir la taille du texte à 100 % (Ctrl + 0)",
        )  # type: ignore[attr-defined]
        self.btn_zoom_in = make_styled_button(
            zoom_bar,
            text="A+",
            command=lambda: self._adjust_font_scale(0.1),
            variant="secondary",
            tooltip="Agrandir la taille du texte (Ctrl + +)",
        )  # type: ignore[attr-defined]
        for btn, w_px in (
            (self.btn_zoom_out, 36),
            (self.btn_zoom_reset, 56),
            (self.btn_zoom_in, 36),
        ):
            if HAS_CTK and ctk is not None and isinstance(btn, ctk.CTkButton):
                btn.configure(width=w_px, height=30)
            else:
                btn.configure(padx=8, pady=4)
            btn.pack(side="left", padx=(0, 3))

    def _build_layout(self) -> None:
        """Construit la barre latérale fixe et la zone de contenu principale."""
        root_shell = tk.Frame(self, bg=UI_COLORS["bg"])  # type: ignore[arg-type]
        root_shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(root_shell, bg=UI_COLORS["sidebar"], width=236)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        brand = tk.Frame(self.sidebar, bg=UI_COLORS["sidebar"], padx=14, pady=10)
        brand.pack(fill="x")
        lbl_app = tk.Label(
            brand,
            text="AnonVault",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(14), "bold"),
        )
        lbl_app.pack(anchor="w")
        register_scalable_font(lbl_app, "Segoe UI", 14, "bold")
        self.sidebar_ws_var = tk.StringVar(value="Aucun dossier actif")
        lbl_ws = tk.Label(
            brand,
            textvariable=self.sidebar_ws_var,
            bg=UI_COLORS["sidebar"],
            fg="#93c5fd",
            font=("Segoe UI", scaled_size(8), "bold"),
            wraplength=205,
            justify="left",
        )
        lbl_ws.pack(anchor="w", pady=(2, 0))
        register_scalable_font(lbl_ws, "Segoe UI", 8, "bold")
        footer_sb = tk.Frame(self.sidebar, bg=UI_COLORS["sidebar"], padx=10, pady=8)
        footer_sb.pack(fill="x", side="bottom")
        self.btn_workspace_settings = make_styled_button(
            footer_sb,
            text="Paramètres du dossier...",
            command=self._open_workspace_settings_dialog,
            variant="secondary",
        )  # type: ignore[attr-defined]
        make_styled_button(
            footer_sb,
            text="Guide d'export...",
            command=self._show_export_guide_popup,
            variant="secondary",
        ).pack(fill="x", pady=(4, 0))  # type: ignore[attr-defined]
        make_styled_button(
            footer_sb,
            text="Lecteur d'écran",
            command=self._toggle_screen_reader_mode,
            variant="secondary",
        ).pack(fill="x", pady=(4, 0))  # type: ignore[attr-defined]
        self.sidebar_nav_frame = tk.Frame(self.sidebar, bg=UI_COLORS["sidebar"])
        self.sidebar_nav_frame.pack(fill="both", expand=True, pady=(2, 4))
        content_area = tk.Frame(root_shell, bg=UI_COLORS["bg"])
        content_area.pack(side="left", fill="both", expand=True)
        header = tk.Frame(
            content_area,
            bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=8,
        )
        header.pack(fill="x")
        self._build_header_zoom_controls(header)
        header_titles = tk.Frame(header, bg=UI_COLORS["card"])
        header_titles.pack(side="left", fill="x", expand=True)
        self.header_title_var = tk.StringVar(value="AnonVault")
        lbl_ht = tk.Label(
            header_titles,
            textvariable=self.header_title_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(13), "bold"),
        )
        lbl_ht.pack(anchor="w")
        register_scalable_font(lbl_ht, "Segoe UI", 13, "bold")
        self.header_sub_var = tk.StringVar(value="")
        lbl_hs = tk.Label(
            header_titles,
            textvariable=self.header_sub_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(9)),
        )
        lbl_hs.pack(anchor="w", pady=(2, 0))
        register_scalable_font(lbl_hs, "Segoe UI", 9, "normal")
        self._build_status_bars_and_pages(content_area)
