# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran de filtrage des messageries et courriels (Étape 4)."""

import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Tuple
from desktop_app_kit import (
    CleanSegmentedTabs,
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.gui_paginated_page_helper import (
    attach_fixed_page_banner,
    bind_live_search_entry,
    build_step_footer_nav,
)
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


class GuiChatFilterPageMixin:
    """Construit l'écran de filtrage des messageries et courriels."""

    pages: Dict[str, Any]

    def _build_chat_filter_bars(self, card_ch: tk.Frame) -> None:
        """Construit les filtres de statut, volume et recherche."""
        me: Any = self
        row_tabs_ch = tk.Frame(card_ch, bg=UI_COLORS["card"])
        me.chats_filter_bars_anchor = row_tabs_ch
        row_tabs_ch.pack(fill="x", pady=(0, 6))
        lbl_f_ch = tk.Label(
            row_tabs_ch,
            text="Afficher :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f_ch.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f_ch, "Segoe UI", 8, "bold")
        self.chat_filter_view_var = tk.StringVar(value="Tous")
        on_view_chg: Callable[[str], None] = lambda _v: me._on_chat_view_changed()
        self.tabs_chat_view = CleanSegmentedTabs(
            row_tabs_ch,
            [
                ("Tous (0)", "Tous"),
                ("Gardées (0)", "Gardées"),
                ("Mises de côté (0)", "Mises de côté"),
            ],
            self.chat_filter_view_var,
            command=on_view_chg,
        )
        self.tabs_chat_view.pack(side="left", padx=(0, 8))
        self.chat_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_chat_min_msg = make_modern_dropdown(
            row_tabs_ch,
            self.chat_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=115,
            command=on_view_chg,
        )
        self.combo_chat_min_msg.pack(side="left")

    def _build_chat_actions_bar(self, card_ch: tk.Frame) -> None:
        """Construit la barre de recherche et d'actions groupées."""
        me: Any = self
        bar_ch = tk.Frame(
            card_ch,
            bg=UI_COLORS["card_alt"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=8,
            pady=5,
        )
        bar_ch.pack(fill="x", pady=(0, 6))
        self.chat_filter_search_var = tk.StringVar()
        self.ent_chat_search = make_modern_entry(
            bar_ch,
            textvariable=self.chat_filter_search_var,
            width=180,
            placeholder="Rechercher...",
        )
        self.ent_chat_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        bind_live_search_entry(self, self.ent_chat_search, me._on_chat_search_typed)
        on_keep = lambda: me._set_all_chats_selected(True)
        on_ign = lambda: me._set_all_chats_selected(False)
        for txt_b, cmd_b, var_b in (
            ("✓ Garder la sélection", on_keep, "primary"),
            ("✕ Ignorer la sélection", on_ign, "danger_soft"),
        ):
            make_styled_button(bar_ch, text=txt_b, command=cmd_b, variant=var_b).pack(
                side="left", padx=(0, 4)
            )

    def _build_chat_context_menu(
        self, sel: Tuple[str, ...]
    ) -> List[Optional[Tuple[str, Any]]]:
        """Construit le menu contextuel d'une ligne de messagerie."""
        me: Any = self
        n_sel: int = len(sel)
        on_keep = lambda: me._set_all_chats_selected(True)
        on_ign = lambda: me._set_all_chats_selected(False)
        return [
            ("Aperçu des messages...", me._open_chat_preview_dialog),
            None,
            (f"✓ Garder la sélection ({n_sel})", on_keep),
            (f"✕ Ignorer la sélection ({n_sel})", on_ign),
        ]

    def _build_chat_tree_section(self, card_ch: tk.Frame) -> None:
        """Construit le tableau des chats et ses raccourcis uniformes."""
        me: Any = self
        sort_fn = me._sort_chats_by_column
        hdrs = (
            ("keep", "STATUT", 95, "center", lambda: sort_fn("keep")),
            ("platform", "PLATEFORME", 120, "w", lambda: sort_fn("platform")),
            (
                "conversation",
                "CONVERSATION / SUJET",
                195,
                "w",
                lambda: sort_fn("conversation"),
            ),
            ("participants", "PARTICIPANTS", 195, "w", lambda: sort_fn("participants")),
            ("count", "MESSAGES", 85, "center", lambda: sort_fn("count")),
        )
        res = me._build_tree_and_pager(
            card_ch,
            ("keep", "platform", "conversation", "participants", "count"),
            hdrs,
            None,
            me._toggle_selected_chat_filter,
            lambda: me._change_chat_page(-1),
            lambda: me._change_chat_page(1),
        )
        (
            self.chat_filter_tree,
            self.chat_page_info_var,
            self.btn_chat_prev_page,
            self.btn_chat_next_page,
        ) = res
        on_open = lambda _e: me._open_chat_preview_dialog()
        self.chat_filter_tree.bind("<Double-1>", on_open)
        self.chat_filter_tree.bind("<Return>", on_open)
        TreeviewTableHelper.bind_row_context_menu(
            self.chat_filter_tree, self._build_chat_context_menu
        )

    def _build_chat_headers(self, card_ch: tk.Frame) -> None:
        """Construit les libellés de synthèse et le bandeau de chargement."""
        self.chat_files_summary_var = tk.StringVar(
            value="Sources de messageries et courriels détectées : aucune."
        )
        lbl_cf = tk.Label(
            card_ch,
            textvariable=self.chat_files_summary_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_cf.pack(anchor="w")
        register_scalable_font(lbl_cf, "Segoe UI", 8, "normal")
        self.chat_filter_summary_var = tk.StringVar(value="0 fil(s) de discussion.")
        lbl_cs = tk.Label(
            card_ch,
            textvariable=self.chat_filter_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_cs.pack(anchor="w", pady=(2, 6))
        register_scalable_font(lbl_cs, "Segoe UI", 9, "bold")
        banner = attach_fixed_page_banner(
            self, card_ch, "chats", "Analyse des messageries et courriels en cours..."
        )
        self.chats_loading_box, self.chats_loading_text_var, self.chats_loading_pbar = (
            banner
        )

    def _build_page_chats(self) -> None:
        """Construit l'écran des messageries et courriels (Étape 4)."""
        me: Any = self
        page = self.pages["chats"]
        card_ch = make_card(
            page,
            title="Vérifier les messageries et courriels, et filtrer les fils",
            subtitle=(
                "Double-clic / Entrée : aperçu • Espace : basculer"
                " • Chats et courriels (.pst, .mbox, .eml, .msg)."
            ),
            accent_color=UI_COLORS["primary"],
        )
        self._build_chat_headers(card_ch)
        self._build_chat_filter_bars(card_ch)
        self._build_chat_actions_bar(card_ch)
        self._build_chat_tree_section(card_ch)
        build_step_footer_nav(
            page,
            "<- Retour (Exports SMS)",
            lambda: me._show_page("sms"),
            "Étape suivante : Choisir l'objectif ->",
            me._save_chat_filter_and_continue,
        )
