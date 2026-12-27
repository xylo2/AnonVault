# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction de la barre d'actions et du tableau de l'Étape 2."""

import tkinter as tk
from doc_anonymizer.gui_loading_banner import create_loading_banner
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_card,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def build_contact_actions_row(host: object, card_c: tk.Frame) -> None:
    """Construit la barre de recherche et d'actions groupées de l'Étape 2."""
    bar_actions = tk.Frame(
        card_c,
        bg=UI_COLORS["card_alt"],
        highlightbackground=UI_COLORS["border"],
        highlightthickness=1,
        padx=8,
        pady=5,
    )
    bar_actions.pack(fill="x", pady=(0, 6))
    host.contact_filter_search_var = tk.StringVar()  # type: ignore[attr-defined]
    host.ent_contact_search = make_modern_entry(  # type: ignore[attr-defined]
        bar_actions,
        textvariable=host.contact_filter_search_var,  # type: ignore[attr-defined]
        width=130,
        placeholder="Rechercher...",
    )
    host.ent_contact_search.pack(side="left", fill="x", expand=True, padx=(0, 8))  # type: ignore[attr-defined]
    for seq in (
        "<KeyRelease>",
        "<FocusOut>",
        "<<Paste>>",
        "<Control-v>",
        "<Control-V>",
    ):
        host.ent_contact_search.bind(  # type: ignore[attr-defined]
            seq,
            lambda _e: host.after_idle(host._on_contact_search_typed),  # type: ignore[attr-defined]
            add="+",
        )
    for txt_b, var_b, cmd_b in (
        ("✓ Garder", "primary", lambda: host._apply_contact_decision_batch("keep")),  # type: ignore[attr-defined]
        (
            "✕ Écarter",
            "danger_soft",
            lambda: host._apply_contact_decision_batch("ignore"),
        ),  # type: ignore[attr-defined]
        (
            "↺ À trier",
            "secondary",
            lambda: host._apply_contact_decision_batch("undecided"),
        ),  # type: ignore[attr-defined]
        ("⇄ Fusionner", "secondary", host._merge_selected_contacts_ui),  # type: ignore[attr-defined]
        ("⑂ Défusionner", "secondary", host._split_selected_contact_ui),  # type: ignore[attr-defined]
    ):
        make_styled_button(
            bar_actions, text=txt_b, command=cmd_b, variant=var_b, height=32
        ).pack(side="left", padx=(0, 4))


def build_contact_setup_page(host: object) -> None:
    """Construit l'écran complet des contacts (Étape 2) avec barre animée."""
    page = host.pages["setup"]  # type: ignore[attr-defined]
    card_c = make_card(
        page,
        title="Vérifier les carnets détectés et les contacts à anonymiser",
        subtitle="Double-clic : À trier -> Garder -> Mis de côté. Clic droit, Maj/Ctrl+Clic ou"
        " Ctrl+A.",
        accent_color=UI_COLORS["primary"],
    )
    host.contact_filter_summary_var = tk.StringVar(value="0 contact(s).")  # type: ignore[attr-defined]
    lbl_sum = tk.Label(
        card_c,
        textvariable=host.contact_filter_summary_var,  # type: ignore[attr-defined]
        bg=UI_COLORS["card"],
        fg="#1d4ed8",
        font=("Segoe UI", scaled_size(9), "bold"),
    )
    lbl_sum.pack(anchor="w", pady=(0, 4))
    register_scalable_font(lbl_sum, "Segoe UI", 9, "bold")
    (
        host.contacts_loading_box,  # type: ignore[attr-defined]
        host.contacts_loading_text_var,  # type: ignore[attr-defined]
        host.contacts_loading_pbar,  # type: ignore[attr-defined]
    ) = create_loading_banner(card_c, "Chargement et analyse des contacts...")
    host.contacts_filter_bars_anchor = tk.Frame(card_c, bg=UI_COLORS["card"])  # type: ignore[attr-defined]
    host.contacts_filter_bars_anchor.pack(fill="x")  # type: ignore[attr-defined]
    host._build_contact_filter_bars(host.contacts_filter_bars_anchor)  # type: ignore[attr-defined]
    build_contact_actions_row(host, card_c)
    cols_c = ("keep", "alias", "source", "domain", "phones", "emails", "count")
    sort_c = host._sort_contacts_by_column  # type: ignore[attr-defined]
    hdrs_c = (
        ("keep", "STATUT", 90, "center", lambda: sort_c("keep")),
        ("alias", "CONTACT", 150, "w", lambda: sort_c("alias")),
        ("source", "SOURCE", 105, "center", lambda: sort_c("source")),
        ("domain", "DOMAINE", 110, "w", lambda: sort_c("domain")),
        ("phones", "TÉLÉPHONE", 110, "w", lambda: sort_c("phones")),
        ("emails", "EMAIL", 140, "w", lambda: sort_c("emails")),
        ("count", "MSGS", 68, "center", lambda: sort_c("count")),
    )
    (
        host.contacts_filter_tree,  # type: ignore[attr-defined]
        host.contact_page_info_var,  # type: ignore[attr-defined]
        host.btn_contact_prev_page,  # type: ignore[attr-defined]
        host.btn_contact_next_page,  # type: ignore[attr-defined]
    ) = host._build_tree_and_pager(  # type: ignore[attr-defined]
        card_c,
        cols_c,
        hdrs_c,
        host._toggle_contact_row_by_id,  # type: ignore[attr-defined]
        host._toggle_selected_contact_filter,  # type: ignore[attr-defined]
        lambda: host._change_contact_page(-1),  # type: ignore[attr-defined]
        lambda: host._change_contact_page(1),  # type: ignore[attr-defined]
        selectmode="extended",
    )
    TreeviewTableHelper.bind_row_context_menu(
        host.contacts_filter_tree,
        host._build_contact_context_menu,  # type: ignore[attr-defined]
    )
    nav_c = tk.Frame(page, bg=UI_COLORS["bg"])
    nav_c.pack(fill="x", pady=(6, 0))
    make_styled_button(
        nav_c,
        text="<- Retour (Dépôt des pièces)",
        command=host._go_back_from_setup,  # type: ignore[attr-defined]
        variant="secondary",
        height=36,
    ).pack(side="left")
    make_styled_button(
        nav_c,
        text="Étape suivante : Exports SMS ->",
        command=host._save_contact_filter_and_continue,  # type: ignore[attr-defined]
        variant="primary",
        height=36,
    ).pack(side="right")
