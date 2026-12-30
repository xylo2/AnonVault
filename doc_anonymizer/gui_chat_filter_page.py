# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran de filtrage des messageries et courriels (Étape 4)."""

import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_loading_banner import create_loading_banner
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    CleanSegmentedTabs,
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


class GuiChatFilterPageMixin:
    """Construit l'écran de filtrage des messageries et courriels."""

    pages: Dict[str, Any]

    def _build_chat_filter_bars(self, card_ch: tk.Frame) -> None:
        """Construit les filtres de statut, volume et recherche."""
        row_tabs_ch = tk.Frame(card_ch, bg=UI_COLORS["card"])
        self.chats_filter_bars_anchor = row_tabs_ch  # type: ignore[attr-defined]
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
        on_view_chg: Callable[[str], None] = (
            lambda _v: self._on_chat_view_changed()  # type: ignore[attr-defined]
        )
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
        on_typed = self._on_chat_search_typed  # type: ignore[attr-defined]
        for seq in (
            "<KeyRelease>",
            "<FocusOut>",
            "<<Paste>>",
            "<Control-v>",
            "<Control-V>",
        ):
            self.ent_chat_search.bind(
                seq,
                lambda _e: self.after_idle(on_typed),
                add="+",  # type: ignore[attr-defined]
            )
        on_keep = lambda: self._set_all_chats_selected(True)  # type: ignore[attr-defined]
        on_ign = lambda: self._set_all_chats_selected(False)  # type: ignore[attr-defined]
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
        n_sel: int = len(sel)
        on_keep = lambda: self._set_all_chats_selected(True)  # type: ignore[attr-defined]
        on_ign = lambda: self._set_all_chats_selected(False)  # type: ignore[attr-defined]
        return [
            ("Aperçu des messages...", self._open_chat_preview_dialog),  # type: ignore[attr-defined]
            None,
            (f"✓ Garder la sélection ({n_sel})", on_keep),
            (f"✕ Ignorer la sélection ({n_sel})", on_ign),
        ]

    def _build_chat_nav_bar(self, page: Any) -> None:
        """Construit la barre de navigation inférieure de l'Étape 4."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        nav_ch = tk.Frame(page, bg=UI_COLORS["bg"])
        nav_ch.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav_ch,
            text="<- Retour (Exports SMS)",
            command=lambda: self._show_page("sms"),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")
        next_lbl: str = "Étape suivante : Choisir l'objectif ->"
        on_save = self._save_chat_filter_and_continue  # type: ignore[attr-defined]
        if use_ctk and ctk is not None:
            btn_next = ctk.CTkButton(
                nav_ch,
                text=next_lbl,
                command=on_save,
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(btn_next, "Segoe UI", 11, "bold")
            btn_next.pack(side="right")
        else:
            make_styled_button(
                nav_ch, text=next_lbl, command=on_save, variant="primary"
            ).pack(side="right")

    def _build_chat_tree_section(self, card_ch: tk.Frame) -> None:
        """Construit le tableau des chats et ses raccourcis uniformes."""
        sort_fn = self._sort_chats_by_column  # type: ignore[attr-defined]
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
        (
            self.chat_filter_tree,
            self.chat_page_info_var,
            self.btn_chat_prev_page,
            self.btn_chat_next_page,
        ) = self._build_tree_and_pager(  # type: ignore[attr-defined]
            card_ch,
            ("keep", "platform", "conversation", "participants", "count"),
            hdrs,
            None,
            self._toggle_selected_chat_filter,  # type: ignore[attr-defined]
            lambda: self._change_chat_page(-1),  # type: ignore[attr-defined]
            lambda: self._change_chat_page(1),  # type: ignore[attr-defined]
        )
        on_open = lambda _e: self._open_chat_preview_dialog()  # type: ignore[attr-defined]
        self.chat_filter_tree.bind("<Double-1>", on_open)
        self.chat_filter_tree.bind("<Return>", on_open)
        TreeviewTableHelper.bind_row_context_menu(
            self.chat_filter_tree, self._build_chat_context_menu
        )

    def _build_page_chats(self) -> None:
        """Construit l'écran des messageries et courriels (Étape 4)."""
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
        (
            self.chats_loading_box,
            self.chats_loading_text_var,
            self.chats_loading_pbar,
        ) = create_loading_banner(
            card_ch, "Analyse des messageries et courriels en cours..."
        )
        self._build_chat_filter_bars(card_ch)
        self._build_chat_actions_bar(card_ch)
        self._build_chat_tree_section(card_ch)
        self._build_chat_nav_bar(page)
