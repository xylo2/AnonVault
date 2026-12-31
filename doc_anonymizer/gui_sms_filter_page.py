# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction de l'écran de filtrage des exports SMS."""

import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple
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


class GuiSmsFilterPageMixin:
    """Construit l'écran SMS avec aperçu contextuel et association de contact."""

    pages: Dict[str, Any]

    def _build_sms_filter_bars(self, card_s: tk.Frame) -> None:
        """Construit les onglets de statut et le filtre de volume SMS."""
        me: Any = self
        row_tabs_s = tk.Frame(card_s, bg=UI_COLORS["card"])
        me.sms_filter_bars_anchor = row_tabs_s
        row_tabs_s.pack(fill="x", pady=(0, 6))
        lbl_f_s = tk.Label(
            row_tabs_s,
            text="Afficher :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f_s.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f_s, "Segoe UI", 8, "bold")
        self.sms_filter_view_var = tk.StringVar(value="Tous")
        sms_tabs = [
            ("Tous (0)", "Tous"),
            ("Gardés (0)", "Gardés"),
            ("Mis de côté (0)", "Mis de côté"),
            ("Numéros courts (0)", "Numéros courts"),
        ]
        on_chg = lambda _v: me._on_sms_view_changed()
        self.tabs_sms_view = CleanSegmentedTabs(
            row_tabs_s, sms_tabs, self.sms_filter_view_var, command=on_chg
        )
        self.tabs_sms_view.pack(side="left", padx=(0, 8))
        self.sms_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_sms_min_msg = make_modern_dropdown(
            row_tabs_s,
            self.sms_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=115,
            command=on_chg,
        )
        self.combo_sms_min_msg.pack(side="left")

    def _build_sms_actions_bar(self, card_s: tk.Frame) -> None:
        """Construit la barre de recherche et d'actions groupées SMS."""
        me: Any = self
        bar_s = tk.Frame(
            card_s,
            bg=UI_COLORS["card_alt"],
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
            padx=8,
            pady=5,
        )
        bar_s.pack(fill="x", pady=(0, 6))
        self.sms_filter_search_var = tk.StringVar()
        self.ent_sms_search = make_modern_entry(
            bar_s,
            textvariable=self.sms_filter_search_var,
            width=180,
            placeholder="Rechercher...",
        )
        self.ent_sms_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        bind_live_search_entry(self, self.ent_sms_search, me._on_sms_search_typed)
        on_keep = lambda: me._set_all_sms_numbers_selected(True)
        on_excl = lambda: me._set_all_sms_numbers_selected(False)
        buttons = (
            ("Aperçu des messages", me._open_sms_preview_dialog, "secondary"),
            ("Associer un contact...", me._open_sms_assign_contact_dialog, "secondary"),
            ("✓ Garder la sélection", on_keep, "primary"),
            ("✕ Exclure la sélection", on_excl, "danger_soft"),
            ("Exclure courts", me._deselect_short_sms_numbers, "secondary"),
        )
        for txt_b, cmd_b, var_b in buttons:
            make_styled_button(bar_s, text=txt_b, command=cmd_b, variant=var_b).pack(
                side="left", padx=(0, 4)
            )

    def _build_sms_context_menu(
        self, sel: Tuple[str, ...]
    ) -> List[Optional[Tuple[str, Any]]]:
        """Construit le menu contextuel du tableau SMS."""
        me: Any = self
        n_sel: int = len(sel)
        on_keep = lambda: me._set_all_sms_numbers_selected(True)
        on_excl = lambda: me._set_all_sms_numbers_selected(False)
        return [
            ("Aperçu des messages", me._open_sms_preview_dialog),
            ("Associer / créer un contact...", me._open_sms_assign_contact_dialog),
            None,
            (f"✓ Garder la sélection ({n_sel})", on_keep),
            (f"✕ Exclure la sélection ({n_sel})", on_excl),
            None,
            ("Exclure tous les numéros courts", me._deselect_short_sms_numbers),
        ]

    def _build_sms_tree_section(self, card_s: tk.Frame) -> None:
        """Construit le tableau paginé SMS et ses raccourcis uniformes."""
        me: Any = self
        sort_fn = me._sort_sms_by_column
        hdrs_s = (
            ("keep", "STATUT", 95, "center", lambda: sort_fn("keep")),
            ("phone", "NUMÉRO DE TÉLÉPHONE", 165, "w", lambda: sort_fn("phone")),
            ("name", "CONTACT ASSOCIÉ", 240, "w", lambda: sort_fn("name")),
            ("count", "MESSAGES", 90, "center", lambda: sort_fn("count")),
        )
        res = me._build_tree_and_pager(
            card_s,
            ("keep", "phone", "name", "count"),
            hdrs_s,
            None,
            me._toggle_selected_sms_filter,
            lambda: me._change_sms_page(-1),
            lambda: me._change_sms_page(1),
        )
        (
            self.sms_filter_tree,
            self.sms_page_info_var,
            self.btn_sms_prev_page,
            self.btn_sms_next_page,
        ) = res
        on_prev = lambda _e: me._open_sms_preview_dialog()
        self.sms_filter_tree.bind("<Double-1>", on_prev)
        self.sms_filter_tree.bind("<Return>", on_prev)
        TreeviewTableHelper.bind_row_context_menu(
            self.sms_filter_tree, self._build_sms_context_menu
        )

    def _build_page_sms(self) -> None:
        """Construit l'écran SMS (bandeau unifié, filtres, actions et aperçu)."""
        me: Any = self
        page = self.pages["sms"]
        card_s = make_card(
            page,
            title="Vérifier les exports SMS détectés et filtrer les numéros",
            subtitle=(
                "Double-clic / Entrée : Aperçu des messages • Espace : Basculer"
                " • Clic droit ou Ctrl+A."
            ),
            accent_color=UI_COLORS["primary"],
        )
        self.sms_files_summary_var = tk.StringVar(
            value="Exports SMS (.xml) détectés : aucun."
        )
        lbl_f = tk.Label(
            card_s,
            textvariable=self.sms_files_summary_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_f.pack(anchor="w")
        register_scalable_font(lbl_f, "Segoe UI", 8, "normal")
        self.sms_filter_summary_var = tk.StringVar(value="0 numéro(s).")
        lbl_s = tk.Label(
            card_s,
            textvariable=self.sms_filter_summary_var,
            bg=UI_COLORS["card"],
            fg="#1d4ed8",
            font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_s.pack(anchor="w", pady=(2, 6))
        register_scalable_font(lbl_s, "Segoe UI", 9, "bold")
        banner = attach_fixed_page_banner(
            self, card_s, "sms", "Analyse des exports SMS en cours..."
        )
        self.sms_loading_box, self.sms_loading_text_var, self.sms_loading_pbar = banner
        self._build_sms_filter_bars(card_s)
        self._build_sms_actions_bar(card_s)
        self._build_sms_tree_section(card_s)
        build_step_footer_nav(
            page,
            "<- Retour (Contacts)",
            lambda: me._show_page("setup"),
            "Étape suivante : Messageries & Chats ->",
            me._save_sms_filter_and_continue,
        )
