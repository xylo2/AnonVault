# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_gate_mixin.py."""

import os
import tkinter as tk
from tkinter import messagebox
from typing import Any, List, Optional, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_widgets import HAS_CTK, UI_COLORS, ctk


class GuiGateMixin:
    """Gère la sélection, la création et le rafraîchissement des dossiers isolés."""

    controller: Any
    current_ini_var: tk.StringVar
    active_ws_badge_var: tk.StringVar
    workspaces: List[Tuple[str, str]]
    gate_action_var: tk.StringVar
    gate_existing_var: tk.StringVar
    gate_new_name_var: tk.StringVar
    frame_gate_existing: tk.Frame
    frame_gate_create: tk.Frame
    combo_gate_ws: Any

    def _on_gate_segment_changed(self, value: str) -> None:
        """Bascule entre l'onglet d'ouverture et de création de dossier."""
        low_v: str = value.lower()
        self.gate_action_var.set(
            "open" if "open" in low_v or "existant" in low_v else "create"
        )
        self._sync_gate_action_panels()

    def _sync_gate_action_panels(self) -> None:
        """Affiche le formulaire correspondant à l'action sélectionnée."""
        self.frame_gate_existing.pack_forget()
        self.frame_gate_create.pack_forget()
        is_open: bool = self.gate_action_var.get() == "open" and bool(self.workspaces)
        if not is_open:
            self.gate_action_var.set("create")
        btn_open = getattr(self, "btn_tab_open", None)
        btn_create = getattr(self, "btn_tab_create", None)
        if btn_open is not None and btn_create is not None:
            if HAS_CTK and ctk is not None and isinstance(btn_open, ctk.CTkButton):
                btn_open.configure(
                    fg_color=UI_COLORS["tab_active_bg"] if is_open else "transparent",
                    hover_color=UI_COLORS["tab_active_bg"] if is_open else "#cbd5e1",
                    text_color=UI_COLORS["tab_active_fg"]
                    if is_open
                    else UI_COLORS["tab_inactive_fg"],
                )
                btn_create.configure(
                    fg_color=UI_COLORS["tab_active_bg"]
                    if not is_open
                    else "transparent",
                    hover_color=UI_COLORS["tab_active_bg"]
                    if not is_open
                    else "#cbd5e1",
                    text_color=UI_COLORS["tab_active_fg"]
                    if not is_open
                    else UI_COLORS["tab_inactive_fg"],
                )
            else:
                btn_open.configure(
                    bg=UI_COLORS["tab_active_bg"] if is_open else UI_COLORS["tab_rail"],
                    fg=UI_COLORS["tab_active_fg"]
                    if is_open
                    else UI_COLORS["tab_inactive_fg"],
                )
                btn_create.configure(
                    bg=UI_COLORS["tab_active_bg"]
                    if not is_open
                    else UI_COLORS["tab_rail"],
                    fg=UI_COLORS["tab_active_fg"]
                    if not is_open
                    else UI_COLORS["tab_inactive_fg"],
                )
        (self.frame_gate_existing if is_open else self.frame_gate_create).pack(
            fill="x", pady=(8, 4)
        )

    def _refresh_gate_workspace_panel(self) -> None:
        """Actualise la liste des dossiers isolés disponibles à l'accueil."""
        self.workspaces = self.controller.list_workspaces()
        seg_w = getattr(self, "seg_gate_action", None)
        if seg_w is not None:
            (
                seg_w.pack(anchor="w", pady=(0, 6))
                if self.workspaces
                else seg_w.pack_forget()
            )
        if self.workspaces:
            labels = [lbl for lbl, _ in self.workspaces]
            pref_ini: str = (
                self.current_ini_var.get()
                or self.controller.get_last_opened_workspace()
            )
            cur_idx: int = next(
                (
                    i
                    for i, (_, p) in enumerate(self.workspaces)
                    if pref_ini and os.path.abspath(p) == os.path.abspath(pref_ini)
                ),
                0,
            )
            self.combo_gate_ws.configure(values=labels)
            self.combo_gate_ws.set(labels[cur_idx])
            self.gate_existing_var.set(labels[cur_idx])
            self.gate_action_var.set("open")
        else:
            self.gate_action_var.set("create")
        self._sync_gate_action_panels()

    def _confirm_gate_and_workspace(self) -> None:
        """Valide le choix du dossier existant ou crée le nouveau dossier."""
        if self.gate_action_var.get() == "open" and self.workspaces:
            selected_lbl: str = self.gate_existing_var.get()
            idx: int = next(
                (
                    i
                    for i, (lbl, _) in enumerate(self.workspaces)
                    if lbl == selected_lbl
                ),
                -1,
            )
            if idx < 0:
                messagebox.showwarning(
                    "Dossier requis", "Veuillez sélectionner un dossier existant."
                )
                return
            _, selected_ini = self.workspaces[idx]
            self._refresh_workspaces(select_ini=selected_ini)
            self._show_page("documents")  # type: ignore[attr-defined]
            return
        raw_name: str = self.gate_new_name_var.get().strip()
        if not raw_name:
            messagebox.showwarning(
                "Nom de dossier obligatoire",
                "Vous devez obligatoirement saisir un nom de dossier pour continuer.",
            )
            return
        try:
            ini_path: str = self.controller.create_workspace(raw_name)
            self.gate_new_name_var.set("")
            self._refresh_workspaces(select_ini=ini_path)
            self._show_page("documents")  # type: ignore[attr-defined]
        except (ValueError, OSError) as exc:
            messagebox.showerror("Erreur", str(exc))

    def _set_active_workspace_labels(self, workspace_label: str) -> None:
        """Met à jour les libellés de dossier actif (badge, barre latérale, titre)."""
        sr_suffix: str = " [Lecteur d'écran]" if _gw.SCREEN_READER_MODE else ""
        base_title: str = "AnonVault — Pièces protégées"
        sidebar_var = getattr(self, "sidebar_ws_var", None)
        if workspace_label:
            self.active_ws_badge_var.set(f"Dossier actif : {workspace_label}")
            if sidebar_var is not None:
                sidebar_var.set(f"Dossier : {workspace_label}")
            self.title(f"{base_title} — Dossier : {workspace_label}{sr_suffix}")  # type: ignore[attr-defined]
        else:
            self.active_ws_badge_var.set("Dossier : aucun")
            if sidebar_var is not None:
                sidebar_var.set("Aucun dossier actif")
            self.title(f"{base_title}{sr_suffix}")  # type: ignore[attr-defined]

    def _refresh_workspaces(self, select_ini: Optional[str] = None) -> None:
        """Active le dossier sélectionné et réinitialise les caches d'affichage."""
        self.workspaces = self.controller.list_workspaces()
        if not self.workspaces:
            self.current_ini_var.set("")
            self._set_active_workspace_labels("")
            return
        target_ref: str = select_ini or self.current_ini_var.get()
        target_idx: int = next(
            (
                i
                for i, (_, p) in enumerate(self.workspaces)
                if target_ref and os.path.abspath(p) == os.path.abspath(target_ref)
            ),
            -1,
        )
        if target_idx < 0:
            self.current_ini_var.set("")
            self._set_active_workspace_labels("")
            return
        lbl, selected_ini = self.workspaces[target_idx]
        self.current_ini_var.set(selected_ini)
        self.controller.save_last_opened_workspace(selected_ini)
        self._set_active_workspace_labels(lbl)
        self._prewarm_cache_result = None
        self.duplicate_filter_items = []
        self.deanon_files = []
        self.deanon_proposals = []
        self._audit_loaded_for_ini = ""
        self._dashboard_loaded_for_ini = ""
        active_key: str = getattr(self, "active_page_key", "")
        if active_key == "audit":
            self._refresh_audit_list()  # type: ignore[attr-defined]
        elif active_key == "run":
            self._refresh_dashboard_cards()  # type: ignore[attr-defined]
