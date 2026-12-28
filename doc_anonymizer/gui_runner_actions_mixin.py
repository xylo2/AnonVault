# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions utilisateur et mise à jour des boutons de l'Étape 6."""

import os
import tkinter as tk
from tkinter import messagebox
from typing import Any
from doc_anonymizer.gui_widgets import set_button_enabled_style


class GuiRunnerActionsMixin:
    """Raccourcis d'ouverture, réinitialisation et état des boutons du runner."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str

    def _open_sms_exports_folder(self) -> None:
        """Ouvre le dossier des exports SMS de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            paths = self.controller.resolve_workspace_paths(ini_path)
            sms_dir: str = os.path.join(paths["sources_dir"], "sms_exports")
            os.makedirs(sms_dir, exist_ok=True)
            self._open_path_in_os(sms_dir)  # type: ignore[attr-defined]

    def _open_chat_exports_folder(self) -> None:
        """Ouvre le dossier des exports de messageries de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            paths = self.controller.resolve_workspace_paths(ini_path)
            chat_dir: str = os.path.join(paths["sources_dir"], "chat_exports")
            os.makedirs(chat_dir, exist_ok=True)
            self._open_path_in_os(chat_dir)  # type: ignore[attr-defined]

    def _open_discovered_contacts_review(self) -> None:
        """Ouvre l'étape 2 filtrée sur les contacts découverts."""
        if getattr(self, "is_running", False):
            return
        self._reviewing_discovered_contacts = True
        self._show_page("setup")  # type: ignore[attr-defined]
        if hasattr(self, "contact_filter_view_var"):
            view_var = self.contact_filter_view_var  # type: ignore[attr-defined]
            view_var.set("Découverts")
            tabs = getattr(self, "tabs_contact_view", None)
            if tabs is not None and hasattr(tabs, "_refresh"):
                tabs._refresh()
            self._on_contact_view_changed()  # type: ignore[attr-defined]

    def _confirm_and_reset_processing(self) -> None:
        """Demande confirmation puis purge les sorties et caches du dossier."""
        self._ensure_run_page_ready()  # type: ignore[attr-defined]
        ini_path: str = self.current_ini_var.get()
        if not ini_path or getattr(self, "is_running", False):
            return
        if not messagebox.askyesno(
            "Réinitialiser le traitement du dossier ?",
            "Cette action supprime les textes extraits, les lots anonymisés, "
            "les rapports d'audit et les caches techniques de ce dossier.\n\n"
            "Vos pièces sources, réglages (config.ini), contacts triés et règles "
            "manuelles sont intégralement conservés.\n\n"
            "Voulez-vous continuer ?",
        ):
            return
        self.controller.reset_workspace_processing(ini_path)
        self._prewarm_cache_result = None
        if hasattr(self, "progress"):
            prog = self.progress  # type: ignore[attr-defined]
            prog.configure(mode="determinate", value=0.0)
        if hasattr(self, "run_progress_label_var"):
            lbl_var = self.run_progress_label_var  # type: ignore[attr-defined]
            lbl_var.set("Traitement réinitialisé — Prêt (0 %).")
        self._refresh_audit_list()  # type: ignore[attr-defined]
        self._refresh_dashboard_cards()  # type: ignore[attr-defined]
        self.status_var.set("Traitement réinitialisé (réglages et contacts conservés).")

    def _refresh_dashboard_buttons(self, ini_path: str, running: bool) -> None:
        """Actualise l'état et la visibilité des boutons d'action à l'Étape 6."""
        has_cnt: bool = hasattr(self.controller, "count_discovered_contacts")
        disc_count: int = (
            self.controller.count_discovered_contacts(ini_path)
            if (not running and has_cnt)
            else 0
        )
        btn_disc = getattr(self, "btn_review_discovered", None)
        if btn_disc is not None:
            if not running and disc_count > 0 and self.workflow_mode != "lawyer":
                btn_disc.configure(
                    text=f"Revoir les {disc_count} contacts découverts ->"
                )
                btn_disc.pack(anchor="w", pady=(0, 6))
            else:
                btn_disc.pack_forget()
        btn_main = self.btn_main_run  # type: ignore[attr-defined]
        btn_reanon = self.btn_fast_reanon  # type: ignore[attr-defined]
        btn_next = self.btn_after_run_next  # type: ignore[attr-defined]
        row_preset = getattr(self, "row_batch_preset", None)
        if self.workflow_mode == "lawyer":
            if row_preset is not None:
                row_preset.pack_forget()
            btn_main.configure(text="Lancer l'extraction et le classement nominatif")
            btn_reanon.pack_forget()
            btn_next.configure(text="Étape suivante : Pack Avocat Nominatif ->")
        else:
            self._sync_batch_preset_from_ini(ini_path)  # type: ignore[attr-defined]
            if row_preset is not None:
                row_preset.pack(before=btn_main.master, fill="x", pady=(0, 8))
            btn_main.configure(text="Lancer l'extraction et l'anonymisation")
            btn_reanon.pack(side="left", padx=(0, 8))
            btn_next.configure(text="Étape suivante : Vérifier les noms ->")
        set_button_enabled_style(btn_next, not running, active_variant="primary")

    def _set_buttons_state(self, enabled: bool) -> None:
        """Active ou désactive les boutons de lancement et d'arrêt."""
        set_button_enabled_style(
            self.btn_main_run,
            enabled,
            active_variant="primary",  # type: ignore[attr-defined]
        )
        set_button_enabled_style(
            self.btn_fast_reanon,
            enabled,
            active_variant="secondary",  # type: ignore[attr-defined]
        )
        btn_rst = getattr(self, "btn_reset_processing", None)
        if btn_rst is not None:
            set_button_enabled_style(btn_rst, enabled, active_variant="danger_soft")
        set_button_enabled_style(
            self.btn_stop,
            not enabled,
            active_variant="danger",  # type: ignore[attr-defined]
        )
        btn_next = getattr(self, "btn_after_run_next", None)
        if btn_next is not None:
            set_button_enabled_style(btn_next, enabled, active_variant="primary")
        btn_disc = getattr(self, "btn_review_discovered", None)
        if not enabled and btn_disc is not None:
            btn_disc.pack_forget()
