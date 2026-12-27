# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran de filtrage des carnets et contacts (Étape 2)."""

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional, Tuple
from desktop_app_kit.tree_pager import build_paginated_treeview
from doc_anonymizer.gui_chat_filter_page import GuiChatFilterPageMixin
from doc_anonymizer.gui_contact_setup_page import (
    build_contact_actions_row,
    build_contact_setup_page,
)
from doc_anonymizer.gui_sms_filter_page import GuiSmsFilterPageMixin
from doc_anonymizer.gui_widgets import (
    CleanSegmentedTabs,
    UI_COLORS,
    make_modern_dropdown,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class GuiPagesFiltersMixin(GuiChatFilterPageMixin, GuiSmsFilterPageMixin):
    """Construit les écrans de filtrage des carnets et des SMS."""

    pages: Dict[str, Any]

    @staticmethod
    def _build_tree_and_pager(
        parent_card: tk.Frame,
        columns: Tuple[str, ...],
        headers: Tuple[Tuple[str, str, int, str, Callable[[], None]], ...],
        on_toggle_row: Callable[[str], None],
        on_space: Callable[[Any], None],
        on_prev: Callable[[], None],
        on_next: Callable[[], None],
        selectmode: str = "extended",
    ) -> Tuple[ttk.Treeview, tk.StringVar, Any, Any]:
        """Délègue la construction du tableau Treeview paginé."""
        return build_paginated_treeview(
            parent_card,
            columns,
            headers,
            on_toggle_row,
            on_space,
            on_prev,
            on_next,
            selectmode=selectmode,
        )

    def _open_manual_contacts_editor(self) -> None:
        """Initialise et ouvre le fichier des règles manuelles du dossier actif."""
        ini_path: str = getattr(self, "current_ini_var", tk.StringVar()).get()
        if not ini_path:
            return
        man_path: str = self.controller.ensure_manual_contacts_file(ini_path)  # type: ignore[attr-defined]
        self._open_path_in_os(man_path)  # type: ignore[attr-defined]

    def _build_contact_context_menu(
        self, sel: Tuple[str, ...]
    ) -> List[Optional[Tuple[str, Callable[[], Any]]]]:
        """Construit les entrées du menu contextuel selon la sélection active."""
        from doc_anonymizer.contact_grouping_service import ContactGroupingService

        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        chosen = [
            items_list[int(i)]
            for i in sel
            if str(i).isdigit() and 0 <= int(i) < len(items_list)
        ]
        entries: List[Optional[Tuple[str, Callable[[], Any]]]] = [
            (
                f"✓ Garder ({len(sel)})",
                lambda: self._apply_contact_decision_batch("keep"),
            ),  # type: ignore[attr-defined]
            (
                f"✕ Mettre de côté ({len(sel)})",
                lambda: self._apply_contact_decision_batch("ignore"),
            ),  # type: ignore[attr-defined]
            (
                f"↺ Remettre à trier ({len(sel)})",
                lambda: self._apply_contact_decision_batch("undecided"),
            ),  # type: ignore[attr-defined]
        ]
        can_rename: bool = len(chosen) == 1
        can_merge: bool = len(chosen) >= 2
        can_split: bool = any(
            ContactGroupingService.is_grouped_contact(it) for it in chosen
        )
        if can_rename or can_merge or can_split:
            entries.append(None)
        if can_rename:
            entries.append(
                ("✎ Renommer ce contact...", self._rename_selected_contact_ui)
            )  # type: ignore[attr-defined]
        if can_merge:
            entries.append(
                (
                    f"⇄ Fusionner la sélection ({len(chosen)})",
                    self._merge_selected_contacts_ui,
                )
            )  # type: ignore[attr-defined]
        if can_split:
            entries.append(
                ("⑂ Défusionner ce contact", self._split_selected_contact_ui)
            )  # type: ignore[attr-defined]
        return entries

    def _build_contact_filter_bars(self, card_c: tk.Frame) -> None:
        """Construit les barres de filtres sur 2 lignes sans débordement droit."""
        row_tabs = tk.Frame(card_c, bg=UI_COLORS["card"])
        row_tabs.pack(fill="x", pady=(0, 5))
        lbl_f_c = tk.Label(
            row_tabs,
            text="Afficher :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f_c.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f_c, "Segoe UI", 8, "bold")
        self.contact_filter_view_var = tk.StringVar(value="Tous")
        tabs_opts = [
            ("Tous (0)", "Tous"),
            ("À trier (0)", "À trier"),
            ("Gardés (0)", "Gardés"),
            ("Mis de côté (0)", "Mis de côté"),
            ("Fusionnés (0)", "Fusionnés"),
            ("Découverts (0)", "Découverts"),
        ]
        self.tabs_contact_view = CleanSegmentedTabs(
            row_tabs,
            tabs_opts,
            self.contact_filter_view_var,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.tabs_contact_view.pack(side="left")
        row_combos = tk.Frame(card_c, bg=UI_COLORS["card"])
        row_combos.pack(fill="x", pady=(0, 6))
        lbl_sub = tk.Label(
            row_combos,
            text="Filtres :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_sub.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_sub, "Segoe UI", 8, "bold")
        self.contact_group_var = tk.StringVar(value="Tous types")
        self.combo_contact_group = make_modern_dropdown(
            row_combos,
            self.contact_group_var,
            ["Tous types", "Fusionnés", "Non fusionnés", "Découverts"],
            width=155,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_contact_group.pack(side="left", padx=(0, 6))
        self.contact_domain_var = tk.StringVar(value="Tous domaines")
        self.combo_contact_domain = make_modern_dropdown(
            row_combos,
            self.contact_domain_var,
            ["Tous domaines"],
            width=190,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_contact_domain.pack(side="left", padx=(0, 6))
        self.contact_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_contact_min_msg = make_modern_dropdown(
            row_combos,
            self.contact_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=145,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_contact_min_msg.pack(side="left")
        make_styled_button(
            row_combos,
            text="Règles manuelles...",
            command=self._open_manual_contacts_editor,
            variant="secondary",
            height=34,
        ).pack(side="right", padx=(8, 0))

    def _build_contact_actions_bar(self, card_c: tk.Frame) -> None:
        """Construit la barre de recherche et d'actions groupées de l'Étape 2."""
        build_contact_actions_row(self, card_c)

    def _build_page_setup(self) -> None:
        """Construit l'écran des contacts (Étape 2) avec mise en page adaptative."""
        build_contact_setup_page(self)
