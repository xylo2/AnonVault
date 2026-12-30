# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction de l'écran de filtrage des exports SMS."""

import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple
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


class GuiSmsFilterPageMixin:
    """Construit l'écran SMS avec aperçu contextuel et association de contact."""

    pages: Dict[str, Any]

    def _build_sms_filter_bars(self, card_s: tk.Frame) -> None:
        """Construit les onglets de statut et le filtre de volume SMS."""
        row_tabs_s = tk.Frame(card_s, bg=UI_COLORS["card"])
        self.sms_filter_bars_anchor = row_tabs_s  # type: ignore[attr-defined]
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
        on_chg = lambda _v: self._on_sms_view_changed()  # type: ignore[attr-defined]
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
        on_typed = self._on_sms_search_typed  # type: ignore[attr-defined]
        for seq in (
            "<KeyRelease>",
            "<FocusOut>",
            "<<Paste>>",
            "<Control-v>",
            "<Control-V>",
        ):
            self.ent_sms_search.bind(
                seq,
                lambda _e: self.after_idle(on_typed),
                add="+",  # type: ignore[attr-defined]
            )
        on_keep = lambda: self._set_all_sms_numbers_selected(True)  # type: ignore[attr-defined]
        on_excl = lambda: self._set_all_sms_numbers_selected(False)  # type: ignore[attr-defined]
        for txt_b, cmd_b, var_b in (
            ("Aperçu des messages", self._open_sms_preview_dialog, "secondary"),  # type: ignore[attr-defined]
            (
                "Associer un contact...",
                self._open_sms_assign_contact_dialog,
                "secondary",
            ),  # type: ignore[attr-defined]
            ("✓ Garder la sélection", on_keep, "primary"),
            ("✕ Exclure la sélection", on_excl, "danger_soft"),
            ("Exclure courts", self._deselect_short_sms_numbers, "secondary"),  # type: ignore[attr-defined]
        ):
            make_styled_button(bar_s, text=txt_b, command=cmd_b, variant=var_b).pack(
                side="left", padx=(0, 4)
            )

    def _build_sms_context_menu(
        self, sel: Tuple[str, ...]
    ) -> List[Optional[Tuple[str, Any]]]:
        """Construit le menu contextuel du tableau SMS."""
        n_sel: int = len(sel)
        on_keep = lambda: self._set_all_sms_numbers_selected(True)  # type: ignore[attr-defined]
        on_excl = lambda: self._set_all_sms_numbers_selected(False)  # type: ignore[attr-defined]
        return [
            ("Aperçu des messages", self._open_sms_preview_dialog),  # type: ignore[attr-defined]
            ("Associer / créer un contact...", self._open_sms_assign_contact_dialog),  # type: ignore[attr-defined]
            None,
            (f"✓ Garder la sélection ({n_sel})", on_keep),
            (f"✕ Exclure la sélection ({n_sel})", on_excl),
            None,
            ("Exclure tous les numéros courts", self._deselect_short_sms_numbers),  # type: ignore[attr-defined]
        ]

    def _build_sms_nav_bar(self, page: Any) -> None:
        """Construit la barre de navigation inférieure de l'Étape 3."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        nav_s = tk.Frame(page, bg=UI_COLORS["bg"])
        nav_s.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav_s,
            text="<- Retour (Contacts)",
            command=lambda: self._show_page("setup"),  # type: ignore[attr-defined]
            variant="secondary",
        ).pack(side="left")
        next_lbl: str = "Étape suivante : Messageries & Chats ->"
        on_next = self._save_sms_filter_and_continue  # type: ignore[attr-defined]
        if use_ctk and ctk is not None:
            btn_next_s = ctk.CTkButton(
                nav_s,
                text=next_lbl,
                command=on_next,
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(btn_next_s, "Segoe UI", 11, "bold")
            btn_next_s.pack(side="right")
        else:
            make_styled_button(
                nav_s, text=next_lbl, command=on_next, variant="primary"
            ).pack(side="right")

    def _build_sms_tree_section(self, card_s: tk.Frame) -> None:
        """Construit le tableau paginé SMS et ses raccourcis uniformes."""
        sort_fn = self._sort_sms_by_column  # type: ignore[attr-defined]
        hdrs_s = (
            ("keep", "STATUT", 95, "center", lambda: sort_fn("keep")),
            ("phone", "NUMÉRO DE TÉLÉPHONE", 165, "w", lambda: sort_fn("phone")),
            ("name", "CONTACT ASSOCIÉ", 240, "w", lambda: sort_fn("name")),
            ("count", "MESSAGES", 90, "center", lambda: sort_fn("count")),
        )
        (
            self.sms_filter_tree,
            self.sms_page_info_var,
            self.btn_sms_prev_page,
            self.btn_sms_next_page,
        ) = self._build_tree_and_pager(  # type: ignore[attr-defined]
            card_s,
            ("keep", "phone", "name", "count"),
            hdrs_s,
            None,
            self._toggle_selected_sms_filter,  # type: ignore[attr-defined]
            lambda: self._change_sms_page(-1),  # type: ignore[attr-defined]
            lambda: self._change_sms_page(1),  # type: ignore[attr-defined]
        )
        on_prev = lambda _e: self._open_sms_preview_dialog()  # type: ignore[attr-defined]
        self.sms_filter_tree.bind("<Double-1>", on_prev)
        self.sms_filter_tree.bind("<Return>", on_prev)
        TreeviewTableHelper.bind_row_context_menu(
            self.sms_filter_tree, self._build_sms_context_menu
        )

    def _build_page_sms(self) -> None:
        """Construit l'écran SMS (bandeau unifié, filtres, actions et aperçu)."""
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
        (
            self.sms_loading_box,
            self.sms_loading_text_var,
            self.sms_loading_pbar,
        ) = create_loading_banner(card_s, "Analyse des exports SMS en cours...")
        self._build_sms_filter_bars(card_s)
        self._build_sms_actions_bar(card_s)
        self._build_sms_tree_section(card_s)
        self._build_sms_nav_bar(page)
