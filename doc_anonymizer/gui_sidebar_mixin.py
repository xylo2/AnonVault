# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Construction et mise à jour rapide de la barre latérale de navigation."""

import tkinter as tk
from typing import Any, Callable, Dict, List, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    register_scalable_font,
    scaled_size,
)


def _create_sidebar_step_btn(
    parent: tk.Frame, use_ctk: bool, command: Callable[[], None]
) -> Any:
    """Instancie un bouton d'étape latéral (CustomTkinter ou Tkinter)."""
    font_spec = ("Segoe UI", scaled_size(9), "normal")
    if use_ctk and ctk is not None:
        btn: Any = ctk.CTkButton(
            parent,
            text="",
            anchor="w",
            height=25,
            corner_radius=7,
            font=font_spec,
            command=command,
        )
    else:
        btn = tk.Button(
            parent,
            text="",
            anchor="w",
            relief="flat",
            bd=0,
            padx=8,
            pady=3,
            activebackground=UI_COLORS["sidebar_hover"],
            activeforeground="#ffffff",
            font=font_spec,
            command=command,
        )
    register_scalable_font(btn, "Segoe UI", 9, "normal")
    return btn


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
        """Retourne les étapes actives filtrées selon le mode et les doublons."""
        mode: str = getattr(self, "workflow_mode", "ia")
        has_dups: bool = bool(getattr(self, "duplicate_filter_items", None))
        active: List[Tuple[str, str, str]] = []
        for key, raw_num, label in self.NAV_STEPS:
            if key == "duplicates" and not has_dups:
                continue
            if mode == "lawyer" and key in self.IA_ONLY_STEP_KEYS:
                continue
            active.append((key, raw_num, label))
        return active

    def _apply_sidebar_btn_style(
        self, btn: Any, text: str, enabled: bool, is_active: bool
    ) -> None:
        """Met à jour le texte et les couleurs d'un bouton latéral sans le recréer."""
        bg_c: str = UI_COLORS["primary"] if is_active else UI_COLORS["sidebar"]
        fg_c: str = "#ffffff" if is_active else ("#cbd5e1" if enabled else "#64748b")
        font_spec = ("Segoe UI", scaled_size(9), "bold" if is_active else "normal")
        state_str: str = "normal" if enabled else "disabled"
        if HAS_CTK and ctk is not None and isinstance(btn, ctk.CTkButton):
            hov = (
                UI_COLORS["primary_hover"] if is_active else UI_COLORS["sidebar_hover"]
            )
            btn.configure(
                text=text,
                fg_color=bg_c,
                hover_color=hov,
                text_color=fg_c,
                font=font_spec,
                state=state_str,
            )
        else:
            btn.configure(
                text=text,
                bg=bg_c,
                fg=fg_c,
                font=font_spec,
                state=state_str,
                cursor="hand2" if enabled else "arrow",
            )

    def _build_sidebar_steps(
        self,
        parent: tk.Frame,
        on_select_page: Callable[[str], None],
        has_workspace: bool = False,
    ) -> None:
        """Construit ou met à jour les boutons d'étapes sans reconstruction lourde."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        cache: Dict[str, Any] = getattr(self, "_sidebar_btn_pool", {})
        if getattr(self, "_sidebar_pool_ctk", None) != use_ctk:
            for child in parent.winfo_children():
                child.destroy()
            cache = {}
            self._sidebar_btn_pool = cache
            self._sidebar_pool_ctk = use_ctk
        nav_items: List[Tuple[str, str, str]] = self._get_active_nav_steps()
        active_keys = {k for k, _, _ in nav_items}
        for key, btn in cache.items():
            if key not in active_keys and btn.winfo_manager():
                btn.pack_forget()
        self.nav_buttons = {}
        for key, step_num, label in nav_items:
            btn = cache.get(key)
            if btn is None or not btn.winfo_exists():
                btn = _create_sidebar_step_btn(
                    parent, use_ctk, lambda k=key: on_select_page(k)
                )
                cache[key] = btn
            enabled: bool = key == "gate" or has_workspace
            is_active: bool = (key == self.active_page_key) and enabled
            self._apply_sidebar_btn_style(
                btn, f" {step_num}. {label}", enabled, is_active
            )
            btn.pack_forget()
            btn.pack(fill="x", padx=8, pady=1)
            self.nav_buttons[key] = btn
