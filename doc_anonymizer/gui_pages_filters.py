# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Module gui_pages_filters.py."""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, Optional, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_chat_filter_page import GuiChatFilterPageMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    CleanSegmentedTabs, HAS_CTK, UI_COLORS, ctk, make_card,
    make_modern_dropdown, make_modern_entry, make_styled_button,
    register_scalable_font, scaled_size,
)


class GuiPagesFiltersMixin(GuiChatFilterPageMixin):
    """Construit les écrans de filtrage des carnets (2) et des SMS (3)."""

    pages: Dict[str, Any]

    @staticmethod
    def _build_tree_and_pager(
        parent_card: tk.Frame, columns: Tuple[str, ...],
        headers: Tuple[Tuple[str, str, int, str, Callable[[], None]], ...],
        on_toggle_row: Callable[[str], None], on_space: Callable[[Any], None],
        on_prev: Callable[[], None], on_next: Callable[[], None],
        selectmode: str = "extended",
    ) -> Tuple[ttk.Treeview, tk.StringVar, Any, Any]:
        """Construit un tableau Treeview paginé avec sélection multiple."""
        box = tk.Frame(
            parent_card, bg=UI_COLORS["card"],
            highlightbackground=UI_COLORS["border"], highlightthickness=1,
        )
        box.pack(fill="both", expand=True, pady=(0, 6))
        tree = ttk.Treeview(
            box, columns=columns, show="headings",
            selectmode=selectmode, style="Modern.Treeview", height=8,
        )
        for col_id, lbl, width, anchor, sort_cb in headers:
            tree.heading(col_id, text=lbl, command=sort_cb)
            tree.column(col_id, width=width, minwidth=40, anchor=anchor)  # type: ignore[arg-type]
        sb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        TreeviewTableHelper.bind_trackpad_safe_toggle(tree, on_toggle_row)

        def _handle_space(ev: Any) -> Optional[str]:
            """Ignore la bascule si Espace vient d'étendre la sélection."""
            state = getattr(tree, "_space_drag_state", None)
            if isinstance(state, dict) and state.get("moved"):
                return "break"
            on_space(ev)
            return None

        tree.bind("<space>", _handle_space)

        def _select_all(_event: Any = None) -> str:
            """Sélectionne toutes les lignes de la page courante (Ctrl+A)."""
            children = tree.get_children()
            if children:
                tree.selection_set(children)
            return "break"

        tree.bind("<Control-a>", _select_all)
        tree.bind("<Control-A>", _select_all)
        pager = tk.Frame(parent_card, bg=UI_COLORS["card"])
        pager.pack(fill="x")
        info_var = tk.StringVar(value="Page 1 / 1")
        lbl_p = tk.Label(
            pager, textvariable=info_var, bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"], font=("Segoe UI", scaled_size(8)),
        )
        lbl_p.pack(side="left")
        register_scalable_font(lbl_p, "Segoe UI", 8, "normal")
        btn_next = make_styled_button(
            pager, text="Suivant >", command=on_next, variant="secondary"
        )
        btn_next.pack(side="right", padx=(4, 0))
        btn_prev = make_styled_button(
            pager, text="< Précédent", command=on_prev, variant="secondary"
        )
        btn_prev.pack(side="right")
        return tree, info_var, btn_prev, btn_next

    def _open_manual_contacts_editor(self) -> None:
        """Initialise et ouvre le fichier des règles manuelles du dossier actif."""
        ini_path: str = getattr(self, "current_ini_var", tk.StringVar()).get()
        if not ini_path:
            return
        man_path: str = self.controller.ensure_manual_contacts_file(ini_path)  # type: ignore[attr-defined]
        self._open_path_in_os(man_path)  # type: ignore[attr-defined]
    def _build_page_setup(self) -> None:
        """Construit l'écran étape 2 (séparation visuelle Filtres vs Actions)."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["setup"]
        card_c = make_card(
            page,
            title="Étape 2 — Vérifier les carnets détectés et les contacts à anonymiser",
            subtitle="Double-clic : À trier -> Garder -> Mis de côté. Clic droit, Maj/Ctrl+Clic ou Ctrl+A.",
            accent_color=UI_COLORS["primary"],
        )
        top_c = tk.Frame(card_c, bg=UI_COLORS["card"])
        top_c.pack(fill="x", pady=(0, 6))
        self.contact_filter_summary_var = tk.StringVar(value="0 contact(s).")
        lbl_sum = tk.Label(
            top_c, textvariable=self.contact_filter_summary_var,
            bg=UI_COLORS["card"], fg="#1d4ed8", font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_sum.pack(side="left")
        register_scalable_font(lbl_sum, "Segoe UI", 9, "bold")
        make_styled_button(
            top_c, text="Règles manuelles...",
            command=self._open_manual_contacts_editor, variant="secondary",
        ).pack(side="right")
        row_filters = tk.Frame(card_c, bg=UI_COLORS["card"])
        row_filters.pack(fill="x", pady=(0, 6))
        lbl_f_c = tk.Label(
            row_filters, text="Afficher :", bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"], font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f_c.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f_c, "Segoe UI", 8, "bold")
        self.contact_filter_view_var = tk.StringVar(value="Tous")
        tabs_opts = [
            ("Tous (0)", "Tous"), ("À trier (0)", "À trier"), ("Gardés (0)", "Gardés"),
            ("Mis de côté (0)", "Mis de côté"), ("Fusionnés (0)", "Fusionnés"),
            ("Découverts (0)", "Découverts"),
        ]
        self.tabs_contact_view = CleanSegmentedTabs(
            row_filters, tabs_opts, self.contact_filter_view_var,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.tabs_contact_view.pack(side="left", padx=(0, 8))
        self.contact_domain_var = tk.StringVar(value="Tous domaines")
        self.combo_contact_domain = make_modern_dropdown(
            row_filters, self.contact_domain_var, ["Tous domaines"], width=155,
            command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_contact_domain.pack(side="left", padx=(0, 6))
        self.contact_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_contact_min_msg = make_modern_dropdown(
            row_filters, self.contact_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=105, command=lambda _v: self._on_contact_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_contact_min_msg.pack(side="left")
        bar_actions = tk.Frame(
            card_c, bg=UI_COLORS["card_alt"],
            highlightbackground=UI_COLORS["border"], highlightthickness=1, padx=8, pady=5,
        )
        bar_actions.pack(fill="x", pady=(0, 6))
        self.contact_filter_search_var = tk.StringVar()
        self.ent_contact_search = make_modern_entry(
            bar_actions, textvariable=self.contact_filter_search_var,
            width=165, placeholder="Rechercher...",
        )
        self.ent_contact_search.pack(side="left", fill="x", expand=True, padx=(0, 8))
        for seq in ("<KeyRelease>", "<FocusOut>", "<<Paste>>", "<Control-v>", "<Control-V>"):
            self.ent_contact_search.bind(
                seq, lambda _e: self.after_idle(self._on_contact_search_typed), add="+"  # type: ignore[attr-defined]
            )
        lbl_act_c = tk.Label(
            bar_actions, text="Actions :", bg=UI_COLORS["card_alt"],
            fg=UI_COLORS["text"], font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_act_c.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_act_c, "Segoe UI", 8, "bold")
        make_styled_button(bar_actions, text="✓ Garder", command=lambda: self._apply_contact_decision_batch("keep"), variant="primary").pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(bar_actions, text="✕ Écarter", command=lambda: self._apply_contact_decision_batch("ignore"), variant="danger_soft").pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(bar_actions, text="↺ À trier", command=lambda: self._apply_contact_decision_batch("undecided"), variant="secondary").pack(side="left", padx=(0, 6))  # type: ignore[attr-defined]
        make_styled_button(bar_actions, text="⇄ Fusionner", command=self._merge_selected_contacts_ui, variant="secondary").pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(bar_actions, text="⑂ Défusionner", command=self._split_selected_contact_ui, variant="secondary").pack(side="left")  # type: ignore[attr-defined]
        cols_c = ("keep", "alias", "source", "domain", "phones", "emails", "count")
        hdrs_c = (
            ("keep", "STATUT", 95, "center", lambda: self._sort_contacts_by_column("keep")),  # type: ignore[attr-defined]
            ("alias", "CONTACT", 150, "w", lambda: self._sort_contacts_by_column("alias")),  # type: ignore[attr-defined]
            ("source", "SOURCE", 115, "center", lambda: self._sort_contacts_by_column("source")),  # type: ignore[attr-defined]
            ("domain", "DOMAINE", 115, "w", lambda: self._sort_contacts_by_column("domain")),  # type: ignore[attr-defined]
            ("phones", "TÉLÉPHONE", 115, "w", lambda: self._sort_contacts_by_column("phones")),  # type: ignore[attr-defined]
            ("emails", "EMAIL", 145, "w", lambda: self._sort_contacts_by_column("emails")),  # type: ignore[attr-defined]
            ("count", "MESSAGES", 75, "center", lambda: self._sort_contacts_by_column("count")),  # type: ignore[attr-defined]
        )
        (
            self.contacts_filter_tree,
            self.contact_page_info_var,
            self.btn_contact_prev_page,
            self.btn_contact_next_page,
        ) = self._build_tree_and_pager(
            card_c, cols_c, hdrs_c,
            self._toggle_contact_row_by_id, self._toggle_selected_contact_filter,  # type: ignore[attr-defined]
            lambda: self._change_contact_page(-1), lambda: self._change_contact_page(1),  # type: ignore[attr-defined]
            selectmode="extended",
        )
        TreeviewTableHelper.bind_row_context_menu(
            self.contacts_filter_tree,
            lambda sel: [
                (f"✓ Garder ({len(sel)})", lambda: self._apply_contact_decision_batch("keep")),  # type: ignore[attr-defined]
                (f"✕ Mettre de côté ({len(sel)})", lambda: self._apply_contact_decision_batch("ignore")),  # type: ignore[attr-defined]
                (f"↺ Remettre à trier ({len(sel)})", lambda: self._apply_contact_decision_batch("undecided")),  # type: ignore[attr-defined]
                None,
                ("✎ Renommer ce contact...", self._rename_selected_contact_ui),  # type: ignore[attr-defined]
                (f"⇄ Fusionner la sélection ({len(sel)})", self._merge_selected_contacts_ui),  # type: ignore[attr-defined]
                ("⑂ Défusionner ce contact", self._split_selected_contact_ui),  # type: ignore[attr-defined]
            ],
        )
        nav_c = tk.Frame(page, bg=UI_COLORS["bg"])
        nav_c.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav_c, text="<- Retour (Étape 1)",
            command=self._go_back_from_setup, variant="secondary",  # type: ignore[attr-defined]
        ).pack(side="left")
        if use_ctk:
            btn_next_c = ctk.CTkButton(
                nav_c, text="Étape suivante : Export contacts (opt.) ->",
                command=self._save_contact_filter_and_continue,  # type: ignore[attr-defined]
                fg_color=UI_COLORS["primary"], hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff", corner_radius=10, height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(btn_next_c, "Segoe UI", 11, "bold")
            btn_next_c.pack(side="right")
        else:
            make_styled_button(
                nav_c, text="Étape suivante : Export contacts (opt.) ->",
                command=self._save_contact_filter_and_continue, variant="primary",  # type: ignore[attr-defined]
            ).pack(side="right")
    def _build_page_sms(self) -> None:
        """Construit l'écran étape 3 (séparation visuelle Filtres vs Actions)."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["sms"]
        card_s = make_card(
            page,
            title="Étape 3 — Vérifier les exports SMS détectés et filtrer les numéros",
            subtitle="Double-clic : basculer. Clic droit, Maj/Ctrl+Clic ou Ctrl+A pour un lot.",
            accent_color=UI_COLORS["primary"],
        )
        self.sms_files_summary_var = tk.StringVar(
            value="Exports SMS (.xml) détectés : aucun."
        )
        lbl_f = tk.Label(
            card_s, textvariable=self.sms_files_summary_var,
            bg=UI_COLORS["card"], fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_f.pack(anchor="w")
        register_scalable_font(lbl_f, "Segoe UI", 8, "normal")
        self.sms_filter_summary_var = tk.StringVar(value="0 numéro(s).")
        lbl_s = tk.Label(
            card_s, textvariable=self.sms_filter_summary_var,
            bg=UI_COLORS["card"], fg="#1d4ed8",
            font=("Segoe UI", scaled_size(9), "bold"),
        )
        lbl_s.pack(anchor="w", pady=(2, 6))
        register_scalable_font(lbl_s, "Segoe UI", 9, "bold")
        row_tabs_s = tk.Frame(card_s, bg=UI_COLORS["card"])
        row_tabs_s.pack(fill="x", pady=(0, 6))
        lbl_f_s = tk.Label(
            row_tabs_s, text="Afficher :", bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"], font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_f_s.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_f_s, "Segoe UI", 8, "bold")
        self.sms_filter_view_var = tk.StringVar(value="Tous")
        sms_tabs = [
            ("Tous (0)", "Tous"), ("Gardés (0)", "Gardés"),
            ("Mis de côté (0)", "Mis de côté"), ("Numéros courts (0)", "Numéros courts"),
        ]
        self.tabs_sms_view = CleanSegmentedTabs(
            row_tabs_s, sms_tabs, self.sms_filter_view_var,
            command=lambda _v: self._on_sms_view_changed(),  # type: ignore[attr-defined]
        )
        self.tabs_sms_view.pack(side="left", padx=(0, 8))
        self.sms_min_msg_var = tk.StringVar(value="Tous msgs")
        self.combo_sms_min_msg = make_modern_dropdown(
            row_tabs_s, self.sms_min_msg_var,
            ["Tous msgs", "≥ 2 msgs", "≥ 5 msgs", "≥ 10 msgs", "≥ 50 msgs"],
            width=115, command=lambda _v: self._on_sms_view_changed(),  # type: ignore[attr-defined]
        )
        self.combo_sms_min_msg.pack(side="left")
        bar_s = tk.Frame(
            card_s, bg=UI_COLORS["card_alt"],
            highlightbackground=UI_COLORS["border"], highlightthickness=1, padx=8, pady=5,
        )
        bar_s.pack(fill="x", pady=(0, 6))
        self.sms_filter_search_var = tk.StringVar()
        self.ent_sms_search = make_modern_entry(
            bar_s, textvariable=self.sms_filter_search_var,
            width=180, placeholder="Rechercher...",
        )
        self.ent_sms_search.pack(side="left", fill="x", expand=True, padx=(0, 10))
        for seq in ("<KeyRelease>", "<FocusOut>", "<<Paste>>", "<Control-v>", "<Control-V>"):
            self.ent_sms_search.bind(
                seq, lambda _e: self.after_idle(self._on_sms_search_typed), add="+"  # type: ignore[attr-defined]
            )
        lbl_act_s = tk.Label(
            bar_s, text="Actions :", bg=UI_COLORS["card_alt"],
            fg=UI_COLORS["text"], font=("Segoe UI", scaled_size(8), "bold"),
        )
        lbl_act_s.pack(side="left", padx=(0, 6))
        register_scalable_font(lbl_act_s, "Segoe UI", 8, "bold")
        make_styled_button(bar_s, text="✓ Garder la sélection", command=lambda: self._set_all_sms_numbers_selected(True), variant="primary").pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(bar_s, text="✕ Exclure la sélection", command=lambda: self._set_all_sms_numbers_selected(False), variant="danger_soft").pack(side="left", padx=(0, 4))  # type: ignore[attr-defined]
        make_styled_button(bar_s, text="Exclure courts", command=self._deselect_short_sms_numbers, variant="secondary").pack(side="left")  # type: ignore[attr-defined]
        cols_s = ("keep", "phone", "name", "count")
        hdrs_s = (
            ("keep", "STATUT", 95, "center", lambda: self._sort_sms_by_column("keep")),  # type: ignore[attr-defined]
            ("phone", "NUMÉRO DE TÉLÉPHONE", 165, "w", lambda: self._sort_sms_by_column("phone")),  # type: ignore[attr-defined]
            ("name", "CONTACT ASSOCIÉ", 240, "w", lambda: self._sort_sms_by_column("name")),  # type: ignore[attr-defined]
            ("count", "MESSAGES", 90, "center", lambda: self._sort_sms_by_column("count")),  # type: ignore[attr-defined]
        )
        (
            self.sms_filter_tree,
            self.sms_page_info_var,
            self.btn_sms_prev_page,
            self.btn_sms_next_page,
        ) = self._build_tree_and_pager(
            card_s, cols_s, hdrs_s,
            self._toggle_sms_row_by_id, self._toggle_selected_sms_filter,  # type: ignore[attr-defined]
            lambda: self._change_sms_page(-1), lambda: self._change_sms_page(1),  # type: ignore[attr-defined]
        )
        TreeviewTableHelper.bind_row_context_menu(
            self.sms_filter_tree,
            lambda sel: [
                (f"✓ Garder la sélection ({len(sel)})", lambda: self._set_all_sms_numbers_selected(True)),  # type: ignore[attr-defined]
                (f"✕ Exclure la sélection ({len(sel)})", lambda: self._set_all_sms_numbers_selected(False)),  # type: ignore[attr-defined]
                None,
                ("Exclure tous les numéros courts", self._deselect_short_sms_numbers),  # type: ignore[attr-defined]
            ],
        )
        nav_s = tk.Frame(page, bg=UI_COLORS["bg"])
        nav_s.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav_s, text="<- Retour (Export contacts)",
            command=lambda: self._show_page("contacts_export"), variant="secondary",  # type: ignore[attr-defined]
        ).pack(side="left")
        if use_ctk:
            btn_next_s = ctk.CTkButton(
                nav_s, text="Étape suivante : Messageries & Chats ->",
                command=self._save_sms_filter_and_continue,  # type: ignore[attr-defined]
                fg_color=UI_COLORS["primary"], hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff", corner_radius=10, height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )
            register_scalable_font(btn_next_s, "Segoe UI", 11, "bold")
            btn_next_s.pack(side="right")
        else:
            make_styled_button(
                nav_s, text="Étape suivante : Messageries & Chats ->",
                command=self._save_sms_filter_and_continue, variant="primary",  # type: ignore[attr-defined]
            ).pack(side="right")
