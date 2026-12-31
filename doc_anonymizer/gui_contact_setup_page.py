# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction de la barre d'actions et du tableau de l'Étape 2."""

import tkinter as tk
from doc_anonymizer.gui_loading_banner import create_loading_banner
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.gui_table_utils import bind_responsive_wraplength


def _build_contact_search_strip(host: object, bar_actions: tk.Frame) -> None:
    """Construit la ligne de recherche et le bouton Règles manuelles."""
    row_search = tk.Frame(bar_actions, bg=UI_COLORS["card_alt"])
    row_search.pack(fill="x", pady=(0, 4))
    host.contact_filter_search_var = tk.StringVar()  # type: ignore[attr-defined]
    ent_search = make_modern_entry(
        row_search,
        textvariable=host.contact_filter_search_var,  # type: ignore[attr-defined]
        width=180,
        placeholder="Rechercher un nom, e-mail, téléphone...",
    )
    host.ent_contact_search = ent_search  # type: ignore[attr-defined]
    ent_search.pack(side="left", fill="x", expand=True, padx=(0, 6))
    on_typed = host._on_contact_search_typed  # type: ignore[attr-defined]
    idle_fn = host.after_idle  # type: ignore[attr-defined]
    for seq in (
        "<KeyRelease>",
        "<FocusOut>",
        "<<Paste>>",
        "<Control-v>",
        "<Control-V>",
    ):
        ent_search.bind(seq, lambda _e: idle_fn(on_typed), add="+")
    make_styled_button(
        row_search,
        text="Règles manuelles...",
        command=host._open_manual_contacts_editor,  # type: ignore[attr-defined]
        variant="secondary",
        height=30,
    ).pack(side="right")


def build_contact_actions_row(host: object, card_c: tk.Frame) -> None:
    """Construit la recherche et les boutons d'action sans débordement droit."""
    bar_actions = tk.Frame(
        card_c,
        bg=UI_COLORS["card_alt"],
        highlightbackground=UI_COLORS["border"],
        highlightthickness=1,
        padx=6,
        pady=4,
    )
    bar_actions.pack(fill="x", pady=(0, 4))
    _build_contact_search_strip(host, bar_actions)
    row_btns = tk.Frame(bar_actions, bg=UI_COLORS["card_alt"])
    row_btns.pack(fill="x")
    batch_fn = host._apply_contact_decision_batch  # type: ignore[attr-defined]
    merge_fn = host._merge_selected_contacts_ui  # type: ignore[attr-defined]
    split_fn = host._split_selected_contact_ui  # type: ignore[attr-defined]
    prev_fn = host._open_contact_preview_dialog  # type: ignore[attr-defined]
    actions = (
        ("Aperçu", "secondary", prev_fn),
        ("✓ Garder", "primary", lambda: batch_fn("keep")),
        ("✕ Écarter", "danger_soft", lambda: batch_fn("ignore")),
        ("↺ À trier", "secondary", lambda: batch_fn("undecided")),
        ("⇄ Fusionner", "secondary", merge_fn),
        ("⑂ Défusionner", "secondary", split_fn),
    )
    for txt_b, var_b, cmd_b in actions:
        make_styled_button(
            row_btns, text=txt_b, command=cmd_b, variant=var_b, height=30
        ).pack(side="left", padx=(0, 4))


def _build_contact_tree_section(host: object, card_c: tk.Frame) -> None:
    """Construit le Treeview paginé de l'Étape 2 et ses raccourcis uniformes."""
    cols_c = ("keep", "alias", "source", "domain", "phones", "emails", "count")
    sort_c = host._sort_contacts_by_column  # type: ignore[attr-defined]
    hdrs_c = (
        ("keep", "STATUT", 76, "center", lambda: sort_c("keep")),
        ("alias", "CONTACT", 150, "w", lambda: sort_c("alias")),
        ("source", "SOURCE", 84, "center", lambda: sort_c("source")),
        ("domain", "DOMAINE", 90, "w", lambda: sort_c("domain")),
        ("phones", "TÉLÉPHONE", 90, "w", lambda: sort_c("phones")),
        ("emails", "EMAIL", 115, "w", lambda: sort_c("emails")),
        ("count", "MSGS", 56, "center", lambda: sort_c("count")),
    )
    res = host._build_tree_and_pager(  # type: ignore[attr-defined]
        card_c,
        cols_c,
        hdrs_c,
        None,
        host._toggle_selected_contact_filter,  # type: ignore[attr-defined]
        lambda: host._change_contact_page(-1),  # type: ignore[attr-defined]
        lambda: host._change_contact_page(1),  # type: ignore[attr-defined]
        selectmode="extended",
    )
    (
        host.contacts_filter_tree,  # type: ignore[attr-defined]
        host.contact_page_info_var,  # type: ignore[attr-defined]
        host.btn_contact_prev_page,  # type: ignore[attr-defined]
        host.btn_contact_next_page,  # type: ignore[attr-defined]
    ) = res
    tree = host.contacts_filter_tree  # type: ignore[attr-defined]
    prev_fn = host._open_contact_preview_dialog  # type: ignore[attr-defined]
    tree.bind("<Double-1>", lambda _e: prev_fn())
    tree.bind("<Return>", lambda _e: prev_fn())
    TreeviewTableHelper.bind_row_context_menu(
        tree,
        host._build_contact_context_menu,  # type: ignore[attr-defined]
    )


def _build_contact_summary_header(host: object, card_c: tk.Frame) -> None:
    """Construit la ligne de synthèse dynamique et le bandeau de chargement."""
    sum_var = tk.StringVar(value="0 contact(s).")
    host.contact_filter_summary_var = sum_var  # type: ignore[attr-defined]
    lbl_sum = tk.Label(
        card_c,
        textvariable=sum_var,
        bg=UI_COLORS["card"],
        fg="#1d4ed8",
        font=("Segoe UI", scaled_size(9), "bold"),
        justify="left",
        anchor="w",
        wraplength=680,
    )
    lbl_sum.pack(anchor="w", fill="x", pady=(0, 3))
    register_scalable_font(lbl_sum, "Segoe UI", 9, "bold")
    bind_responsive_wraplength(card_c, lbl_sum, padding=40, min_width=300)
    banner_host = getattr(host, "page_loading_host", None) or card_c
    banner = create_loading_banner(banner_host, "Chargement et analyse des contacts...")
    box, txt_var, pbar = banner
    setattr(box, "_owner_page", "setup")
    (
        host.contacts_loading_box,  # type: ignore[attr-defined]
        host.contacts_loading_text_var,  # type: ignore[attr-defined]
        host.contacts_loading_pbar,  # type: ignore[attr-defined]
    ) = (box, txt_var, pbar)


def build_contact_setup_page(host: object) -> None:
    """Construit l'écran complet des contacts (Étape 2) avec barre animée."""
    page = host.pages["setup"]  # type: ignore[attr-defined]
    sub_txt: str = (
        "Double-clic / Entrée : Aperçu contact & sources • Espace : Basculer statut"
        " • Clic droit ou Ctrl+A."
    )
    card_c = make_card(
        page,
        title="Vérifier les carnets détectés et les contacts à anonymiser",
        subtitle=sub_txt,
        accent_color=UI_COLORS["primary"],
    )
    _build_contact_summary_header(host, card_c)
    anchor = tk.Frame(card_c, bg=UI_COLORS["card"])
    host.contacts_filter_bars_anchor = anchor  # type: ignore[attr-defined]
    anchor.pack(fill="x")
    host._build_contact_filter_bars(anchor)  # type: ignore[attr-defined]
    build_contact_actions_row(host, card_c)
    _build_contact_tree_section(host, card_c)
    nav_c = tk.Frame(page, bg=UI_COLORS["bg"])
    nav_c.pack(fill="x", pady=(4, 0))
    make_styled_button(
        nav_c,
        text="<- Retour (Dépôt des pièces)",
        command=host._go_back_from_setup,  # type: ignore[attr-defined]
        variant="secondary",
        height=34,
    ).pack(side="left")
    make_styled_button(
        nav_c,
        text="Étape suivante : Exports SMS ->",
        command=host._save_contact_filter_and_continue,  # type: ignore[attr-defined]
        variant="primary",
        height=34,
    ).pack(side="right")
