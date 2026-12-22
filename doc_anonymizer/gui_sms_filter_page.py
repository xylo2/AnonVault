# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Construction de l'écran de filtrage des exports SMS."""

import tkinter as tk
from typing import Any, Dict
from doc_anonymizer import gui_widgets as _gw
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

    def _build_page_sms(self) -> None:
        """Construit l'écran SMS (filtres, actions et aperçu des messages)."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["sms"]
        card_s = make_card(
            page,
            title="Vérifier les exports SMS détectés et filtrer les numéros",
            subtitle=(
                "Entrée : Aperçu des messages • Double-clic : basculer • Clic droit ou"
                " Ctrl+A."
            ),  # fmt: skip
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
        row_tabs_s = tk.Frame(card_s, bg=UI_COLORS["card"])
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
        self.tabs_sms_view = CleanSegmentedTabs(
            row_tabs_s,
            sms_tabs,
            self.sms_filter_view_var,
            command=lambda _v: self._on_sms_view_changed(),
        )  # type: ignore[attr-defined]
        self.tabs_sms_view.pack(side="left", padx=(0, 8))
        self.sms_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_sms_min_msg = make_modern_dropdown(
            row_tabs_s,
            self.sms_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=115,
            command=lambda _v: self._on_sms_view_changed(),
        )  # type: ignore[attr-defined]
        self.combo_sms_min_msg.pack(side="left")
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
        for seq in (
            "<KeyRelease>",
            "<FocusOut>",
            "<<Paste>>",
            "<Control-v>",
            "<Control-V>",
        ):
            self.ent_sms_search.bind(
                seq, lambda _e: self.after_idle(self._on_sms_search_typed), add="+"
            )  # type: ignore[attr-defined]
        make_styled_button(
            bar_s,
            text="Aperçu des messages",
            command=self._open_sms_preview_dialog,
            variant="secondary",
        ).pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(
            bar_s,
            text="Associer un contact...",
            command=self._open_sms_assign_contact_dialog,
            variant="secondary",
        ).pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(
            bar_s,
            text="✓ Garder la sélection",
            command=lambda: self._set_all_sms_numbers_selected(True),
            variant="primary",
        ).pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(
            bar_s,
            text="✕ Exclure la sélection",
            command=lambda: self._set_all_sms_numbers_selected(False),
            variant="danger_soft",
        ).pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(
            bar_s,
            text="Exclure courts",
            command=self._deselect_short_sms_numbers,
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        cols_s = ("keep", "phone", "name", "count")
        hdrs_s = (
            ("keep", "STATUT", 95, "center", lambda: self._sort_sms_by_column("keep")),
            (
                "phone",
                "NUMÉRO DE TÉLÉPHONE",
                165,
                "w",
                lambda: self._sort_sms_by_column("phone"),
            ),
            (
                "name",
                "CONTACT ASSOCIÉ",
                240,
                "w",
                lambda: self._sort_sms_by_column("name"),
            ),
            (
                "count",
                "MESSAGES",
                90,
                "center",
                lambda: self._sort_sms_by_column("count"),
            ),
        )  # type: ignore[attr-defined]
        (
            self.sms_filter_tree,
            self.sms_page_info_var,
            self.btn_sms_prev_page,
            self.btn_sms_next_page,
        ) = self._build_tree_and_pager(
            card_s,
            cols_s,
            hdrs_s,
            self._toggle_sms_row_by_id,
            self._toggle_selected_sms_filter,
            lambda: self._change_sms_page(-1),
            lambda: self._change_sms_page(1),
        )  # type: ignore[attr-defined]
        self.sms_filter_tree.bind(
            "<Return>", lambda _e: self._open_sms_preview_dialog()
        )  # type: ignore[attr-defined]
        TreeviewTableHelper.bind_row_context_menu(
            self.sms_filter_tree,
            lambda sel: [
                ("Aperçu des messages", self._open_sms_preview_dialog),
                (
                    "Associer / créer un contact...",
                    self._open_sms_assign_contact_dialog,
                ),
                None,
                (
                    f"✓ Garder la sélection ({len(sel)})",
                    lambda: self._set_all_sms_numbers_selected(True),
                ),
                (
                    f"✕ Exclure la sélection ({len(sel)})",
                    lambda: self._set_all_sms_numbers_selected(False),
                ),
                None,
                ("Exclure tous les numéros courts", self._deselect_short_sms_numbers),
            ],
        )  # type: ignore[attr-defined]
        nav_s = tk.Frame(page, bg=UI_COLORS["bg"])
        nav_s.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav_s,
            text="<- Retour (Contacts)",
            command=lambda: self._show_page("setup"),
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        if use_ctk:
            btn_next_s = ctk.CTkButton(
                nav_s,
                text="Étape suivante : Messageries & Chats ->",
                command=self._save_sms_filter_and_continue,
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )  # type: ignore[attr-defined]
            register_scalable_font(btn_next_s, "Segoe UI", 11, "bold")
            btn_next_s.pack(side="right")
        else:
            make_styled_button(
                nav_s,
                text="Étape suivante : Messageries & Chats ->",
                command=self._save_sms_filter_and_continue,
                variant="primary",
            ).pack(side="right")  # type: ignore[attr-defined]
