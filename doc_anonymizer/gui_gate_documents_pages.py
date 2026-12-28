# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Écran d'accueil (engagement GPL v3 / dossier) et tableau des pièces."""

import tkinter as tk
from tkinter import ttk
from typing import Any
from doc_anonymizer import gui_widgets as _gw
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


def build_gate_license_card(page: Any) -> None:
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


def _build_gate_segment_tabs(host: Any, card_ws: tk.Frame, f_tab: tuple) -> None:
    """Construit les onglets Ouvrir / Créer de la carte d'accueil."""
    host.gate_action_var = tk.StringVar(value="create")
    host.seg_gate_action = tk.Frame(card_ws, bg=UI_COLORS["tab_rail"], padx=3, pady=3)
    host.btn_tab_open = tk.Button(
        host.seg_gate_action,
        text="Ouvrir un dossier existant",
        relief="flat",
        bd=0,
        padx=12,
        pady=5,
        cursor="hand2",
        font=f_tab,
        command=lambda: host._on_gate_segment_changed("open"),
    )
    host.btn_tab_open.pack(side="left", padx=(0, 3))
    register_scalable_font(host.btn_tab_open, "Segoe UI", 9, "bold")
    host.btn_tab_create = tk.Button(
        host.seg_gate_action,
        text="Créer un nouveau dossier",
        relief="flat",
        bd=0,
        padx=12,
        pady=5,
        cursor="hand2",
        font=f_tab,
        command=lambda: host._on_gate_segment_changed("create"),
    )
    host.btn_tab_create.pack(side="left")
    register_scalable_font(host.btn_tab_create, "Segoe UI", 9, "bold")


def _build_gate_create_panel(host: Any, card_ws: tk.Frame, f_tab: tuple) -> None:
    """Construit le panneau de création d'un nouveau dossier isolé."""
    host.frame_gate_create = tk.Frame(card_ws, bg=UI_COLORS["card"])
    lbl_nw = tk.Label(
        host.frame_gate_create,
        text="Nom du nouveau dossier (obligatoire) :",
        bg=UI_COLORS["card"],
        fg=UI_COLORS["text"],
        font=f_tab,
    )
    lbl_nw.pack(anchor="w", pady=(0, 4))
    register_scalable_font(lbl_nw, "Segoe UI", 9, "bold")
    host.gate_new_name_var = tk.StringVar()
    host.entry_gate_new = make_modern_entry(
        host.frame_gate_create,
        textvariable=host.gate_new_name_var,
        width=360,
        placeholder="Ex: Prudhommes_2026 ou Famille_JAF",
    )
    host.ent_gate_new = host.entry_gate_new
    host.entry_gate_new.pack(anchor="w")
    host.entry_gate_new.bind(
        "<Return>",
        lambda _e: host._confirm_gate_and_workspace(),
    )


def build_gate_workspace_card(host: Any, page: Any) -> None:
    """Construit la carte de sélection ou création du dossier de travail."""
    card_ws = make_card(
        page,
        title="Choix obligatoire du dossier de travail (affaire isolée)",
        subtitle="Chaque affaire possède son espace isolé sous dossiers/<nom>/.",
        accent_color=UI_COLORS["primary"],
    )
    f_tab = ("Segoe UI", scaled_size(9), "bold")
    _build_gate_segment_tabs(host, card_ws, f_tab)
    host.frame_gate_existing = tk.Frame(card_ws, bg=UI_COLORS["card"])
    lbl_ex = tk.Label(
        host.frame_gate_existing,
        text="Dossier existant à ouvrir :",
        bg=UI_COLORS["card"],
        fg=UI_COLORS["text"],
        font=f_tab,
    )
    lbl_ex.pack(anchor="w", pady=(0, 4))
    register_scalable_font(lbl_ex, "Segoe UI", 9, "bold")
    host.gate_existing_var = tk.StringVar()
    host.combo_gate_ws = make_modern_dropdown(
        host.frame_gate_existing,
        host.gate_existing_var,
        [],
        width=340,
    )
    host.combo_gate_ws.pack(anchor="w")
    _build_gate_create_panel(host, card_ws, f_tab)


def build_page_gate(host: Any) -> None:
    """Construit l'écran d'accueil et d'engagement de vigilance humaine."""
    use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
    page = host.pages["gate"]
    build_gate_license_card(page)
    build_gate_workspace_card(host, page)
    actions = tk.Frame(page, bg=UI_COLORS["bg"])
    actions.pack(fill="x", pady=(6, 0))
    make_styled_button(
        actions,
        text="Je refuse et je quitte l'application",
        command=host._on_close_requested,
        variant="danger_soft",
    ).pack(side="left")
    lbl_ok: str = "J'ai compris, je relirai les fichiers — Continuer ->"
    if use_ctk and ctk is not None:
        host.btn_accept_gate = ctk.CTkButton(
            actions,
            text=lbl_ok,
            command=host._confirm_gate_and_workspace,
            fg_color=UI_COLORS["success"],
            hover_color=UI_COLORS["success_hover"],
            text_color="#ffffff",
            corner_radius=10,
            height=40,
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        register_scalable_font(host.btn_accept_gate, "Segoe UI", 11, "bold")
        host.btn_accept_gate.pack(side="right")
    else:
        host.btn_accept_gate = make_styled_button(
            actions,
            text=lbl_ok,
            command=host._confirm_gate_and_workspace,
            variant="success",
        )
        host.btn_accept_gate.pack(side="right")


def configure_links_tree(host: Any, box: tk.Frame) -> None:
    """Initialise le tableau des pièces et ses raccourcis clavier/souris."""
    host.links_tree = ttk.Treeview(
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
        host.links_tree.heading(cid, text=lbl)
        host.links_tree.column(cid, width=w, anchor=anc)
    sb = ttk.Scrollbar(box, orient="vertical", command=host.links_tree.yview)
    host.links_tree.configure(yscrollcommand=sb.set)
    host.links_tree.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    TreeviewTableHelper.enable_selection_checkboxes(host.links_tree)
    on_prev = host._preview_selected_linked_source
    on_rem = lambda _e: host._remove_selected_linked_source()
    host.links_tree.bind("<Double-1>", on_prev)
    host.links_tree.bind("<Return>", on_prev)
    host.links_tree.bind("<Delete>", on_rem)
    host.links_tree.bind("<Control-a>", host._select_all_linked_sources)
    host.links_tree.bind("<Control-A>", host._select_all_linked_sources)
    TreeviewTableHelper.bind_row_context_menu(
        host.links_tree,
        lambda sel: [
            ("Aperçu rapide (20 lignes)", on_prev),
            (
                f"Retirer la sélection ({len(sel)})",
                host._remove_selected_linked_source,
            ),
        ],
    )
