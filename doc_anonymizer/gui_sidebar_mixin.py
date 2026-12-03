# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction de la barre latérale de navigation (étapes 0 à 10)."""

import tkinter as tk
from typing import Any, Callable, Dict, List, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_widgets import (
    HAS_CTK, UI_COLORS, ctk, register_scalable_font, scaled_size,
)


class GuiSidebarMixin:
    """Fournit la barre latérale numérotée et ses états visuels."""

    NAV_STEPS: List[Tuple[str, str, str]] = [
        ("gate", "0", "Engagement & Dossier"),
        ("documents", "1", "Dépôt des pièces"),
        ("duplicates", "1b", "Fichiers en double"),
        ("setup", "2", "Carnets & Contacts"),
        ("sms", "3", "Exports SMS"),
        ("chats", "4", "Messageries & Chats"),
        ("mode", "5", "Objectif (IA / Avocat)"),
        ("run", "6", "Lancer le traitement"),
        ("audit", "7", "Vérification humaine"),
        ("contacts_export", "7b", "Export carnet"),
        ("export", "8", "Résultats & Export"),
        ("deanon", "9", "Désanonymiser IA"),
        ("dossier_builder", "10", "Constituer dossier IA"),
    ]
    IA_ONLY_STEP_KEYS = frozenset(
        {"audit", "contacts_export", "deanon", "dossier_builder"}
    )

    nav_buttons: Dict[str, Any]
    active_page_key: str

    def _get_active_nav_steps(self) -> List[Tuple[str, str, str]]:
        """Retourne les étapes actives selon le mode et les doublons."""
        mode: str = getattr(self, "workflow_mode", "ia")
        has_dups: bool = bool(getattr(self, "duplicate_filter_items", None))
        active: List[Tuple[str, str, str]] = []
        for item in self.NAV_STEPS:
            key: str = item[0]
            if key == "duplicates" and not has_dups:
                continue
            if mode == "lawyer" and key in self.IA_ONLY_STEP_KEYS:
                continue
            active.append(item)
        return active
    def _build_sidebar_steps(
        self,
        parent: tk.Frame,
        on_select_page: Callable[[str], None],
        has_workspace: bool = False,
    ) -> None:
        """Construit ou met à jour les boutons d'étapes dans la barre latérale."""
        use_ctk: bool = bool(
            HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE
        )
        for child in parent.winfo_children():
            child.destroy()
        self.nav_buttons = {}
        nav_items: List[Tuple[str, str, str]] = self._get_active_nav_steps()
        for key, step_num, label in nav_items:
            enabled: bool = key == "gate" or has_workspace
            is_active: bool = (key == self.active_page_key) and enabled
            bg_c: str = UI_COLORS["primary"] if is_active else UI_COLORS["sidebar"]
            fg_c: str = (
                "#ffffff"
                if is_active
                else ("#cbd5e1" if enabled else "#64748b")
            )
            btn_text: str = f" {step_num}. {label}"
            if use_ctk and ctk is not None:
                btn = ctk.CTkButton(
                    parent,
                    text=btn_text,
                    anchor="w",
                    height=33,
                    corner_radius=8,
                    fg_color=bg_c,
                    hover_color=(
                        UI_COLORS["primary_hover"]
                        if is_active
                        else UI_COLORS["sidebar_hover"]
                    ),
                    text_color=fg_c,
                    font=(
                        "Segoe UI",
                        scaled_size(9),
                        "bold" if is_active else "normal",
                    ),
                    state="normal" if enabled else "disabled",
                    command=lambda k=key: on_select_page(k),
                )
                register_scalable_font(
                    btn, "Segoe UI", 9, "bold" if is_active else "normal"
                )
                btn.pack(fill="x", padx=8, pady=2)
            else:
                btn = tk.Button(
                    parent,
                    text=btn_text,
                    anchor="w",
                    relief="flat",
                    bd=0,
                    padx=8,
                    pady=6,
                    bg=bg_c,
                    fg=fg_c,
                    activebackground=UI_COLORS["sidebar_hover"],
                    activeforeground="#ffffff",
                    font=(
                        "Segoe UI",
                        scaled_size(9),
                        "bold" if is_active else "normal",
                    ),
                    state="normal" if enabled else "disabled",
                    cursor="hand2" if enabled else "arrow",
                    command=lambda k=key: on_select_page(k),
                )
                register_scalable_font(
                    btn, "Segoe UI", 9, "bold" if is_active else "normal"
                )
                btn.pack(fill="x", padx=8, pady=2)
            self.nav_buttons[key] = btn
