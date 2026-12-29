# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Orchestration de la navigation, des titres et du chargement paresseux."""

import tkinter as tk
from tkinter import messagebox
from typing import Any, Callable, Dict, List, Tuple
from doc_anonymizer.gui_page_titles import PAGE_TITLES
from doc_anonymizer.gui_sidebar_mixin import GuiSidebarMixin
from doc_anonymizer.gui_widgets import (
    ScrollablePageContainer,
    UI_COLORS,
    register_scalable_font,
    scaled_size,
)


class GuiNavigationMixin(GuiSidebarMixin):
    """Gère les titres d'étapes, la barre de statut et les transitions."""

    PAGE_TITLES: Dict[str, Tuple[str, str]] = PAGE_TITLES

    def _format_page_header(self, page_key: str) -> Tuple[str, str]:
        """Calcule le titre avec compteur 'Étape X / Y' synchronisé."""
        base_title, sub = self.PAGE_TITLES.get(page_key, ("AnonVault", ""))
        if page_key == "export" and getattr(self, "workflow_mode", "ia") == "lawyer":
            base_title = "Générer et exporter le Pack Avocat Nominatif"
            sub = "Recueil chronologique Word, bordereau CSV et médias originaux."
        if page_key == "gate":
            return base_title, sub
        active_steps: List[Tuple[str, str, str]] = [
            step for step in self._get_active_nav_steps() if step[0] != "gate"
        ]
        total_steps: int = len(active_steps)
        step_pos: int = next(
            (i for i, st in enumerate(active_steps, start=1) if st[0] == page_key),
            0,
        )
        if step_pos > 0 and total_steps > 0:
            return f"Étape {step_pos} / {total_steps} — {base_title}", sub
        return base_title, sub

    def _sync_header_and_sidebar(self, page_key: str = "") -> None:
        """Synchronise le compteur d'en-tête et la barre latérale."""
        target_key: str = page_key or getattr(self, "active_page_key", "")
        if not target_key:
            return
        title, sub = self._format_page_header(target_key)
        if hasattr(self, "header_title_var"):
            self.header_title_var.set(title)  # type: ignore[attr-defined]
        if hasattr(self, "header_sub_var"):
            self.header_sub_var.set(sub)  # type: ignore[attr-defined]
        if hasattr(self, "sidebar_nav_frame"):
            ini_var = self.current_ini_var  # type: ignore[attr-defined]
            self._build_sidebar_steps(
                self.sidebar_nav_frame,  # type: ignore[attr-defined]
                self._show_page,
                has_workspace=bool(ini_var.get()),
            )

    def _set_background_task(self, task_key: str, message: str) -> None:
        """Met à jour une tâche de fond et actualise la bannière globale."""
        tasks = getattr(self, "_bg_tasks", {})
        self._bg_tasks = tasks
        if message:
            tasks[task_key] = message
        else:
            tasks.pop(task_key, None)
        self._refresh_global_bg_status()

    def _refresh_global_bg_status(self) -> None:
        """Affiche ou masque la bannière globale des tâches de fond."""
        tasks = getattr(self, "_bg_tasks", {})
        if not hasattr(self, "global_bg_var") or not hasattr(self, "global_bg_frame"):
            return
        if tasks:
            summary: str = " • ".join(str(v) for v in tasks.values() if v)
            self.global_bg_var.set(f"Traitement en cours : {summary}")
            if not self.global_bg_frame.winfo_manager():
                self.global_bg_frame.pack(fill="x", before=self.page_scroller)
        else:
            self.global_bg_var.set("")
            if self.global_bg_frame.winfo_manager():
                self.global_bg_frame.pack_forget()

    def _get_page_builders_map(self) -> Dict[str, Callable[[], None]]:
        """Retourne les constructeurs de pages pour chargement paresseux."""
        return {
            "gate": self._build_page_gate,  # type: ignore[attr-defined]
            "documents": self._build_page_documents,  # type: ignore[attr-defined]
            "duplicates": self._build_page_duplicates,  # type: ignore[attr-defined]
            "setup": self._build_page_setup,  # type: ignore[attr-defined]
            "contacts_export": (
                self._build_page_contacts_export  # type: ignore[attr-defined]
            ),
            "sms": self._build_page_sms,  # type: ignore[attr-defined]
            "chats": self._build_page_chats,  # type: ignore[attr-defined]
            "mode": self._build_page_mode,  # type: ignore[attr-defined]
            "run": self._build_page_run,  # type: ignore[attr-defined]
            "audit": self._build_page_audit,  # type: ignore[attr-defined]
            "export": self._build_page_export,  # type: ignore[attr-defined]
            "deanon": self._build_page_deanonymize,  # type: ignore[attr-defined]
            "dossier_builder": (
                self._build_page_dossier_builder  # type: ignore[attr-defined]
            ),
        }

    def _ensure_page_built(self, page_key: str) -> bool:
        """Construit une page uniquement lors de son premier affichage."""
        builders = self._get_page_builders_map()
        if page_key not in builders:
            return False
        if page_key not in self.pages:
            frame = tk.Frame(self.page_container, bg=UI_COLORS["bg"])
            self.pages[page_key] = frame
            builders[page_key]()
        return True

    def _build_bottom_status_bar(self, content_area: tk.Frame) -> None:
        """Construit la barre de statut inférieure persistante."""
        status_bar = tk.Frame(
            content_area,
            bg="#e2e8f0",
            highlightbackground="#cbd5e1",
            highlightthickness=1,
            height=30,
        )
        status_bar.pack(fill="x", side="bottom")
        status_bar.pack_propagate(False)
        self.status_var = tk.StringVar(
            value="Bienvenue. Choisissez ou créez un dossier pour commencer."
        )
        lbl_st = tk.Label(
            status_bar,
            textvariable=self.status_var,
            bg="#e2e8f0",
            fg="#1e293b",
            font=("Segoe UI", scaled_size(9)),
            anchor="w",
            padx=14,
        )
        lbl_st.pack(side="left", fill="x", expand=True)
        register_scalable_font(lbl_st, "Segoe UI", 9, "normal")

    def _build_status_bars_and_pages(self, content_area: tk.Frame) -> None:
        """Construit les barres de statut, le conteneur et l'accueil."""
        self._bg_tasks: Dict[str, str] = {}
        self.global_bg_frame = tk.Frame(
            content_area,
            bg="#eff6ff",
            highlightbackground="#93c5fd",
            highlightthickness=1,
            padx=12,
            pady=6,
        )
        self.global_bg_var = tk.StringVar(value="")
        lbl_bg = tk.Label(
            self.global_bg_frame,
            textvariable=self.global_bg_var,
            bg="#eff6ff",
            fg="#1e40af",
            font=("Segoe UI", scaled_size(9), "bold"),
            anchor="w",
        )
        lbl_bg.pack(side="left", fill="x", expand=True)
        register_scalable_font(lbl_bg, "Segoe UI", 9, "bold")
        self.page_scroller = ScrollablePageContainer(
            content_area, bg_color=UI_COLORS["bg"], pad_x=16, pad_y=6
        )
        self.page_scroller.pack(fill="both", expand=True)
        self.page_container = self.page_scroller.inner
        self.page_container.grid_rowconfigure(0, weight=1)
        self.page_container.grid_columnconfigure(0, weight=1)
        self.pages = {}
        self._ensure_page_built("gate")
        self.pages["gate"].grid(row=0, column=0, sticky="nsew")
        self._build_bottom_status_bar(content_area)

    def _set_workflow_mode(self, mode: str, navigate: bool = False) -> None:
        """Définit l'objectif actif ('ia' ou 'lawyer') et actualise l'UI."""
        self.workflow_mode = mode if mode in {"ia", "lawyer"} else "ia"
        if hasattr(self, "mode_badge_var"):
            self.mode_badge_var.set(  # type: ignore[attr-defined]
                "Objectif : Avocat (Nominatif)"
                if self.workflow_mode == "lawyer"
                else "Objectif : IA (Anonymisé)"
            )
        if navigate:
            self._show_page("run")
            return
        self._sync_header_and_sidebar()

    def _sync_workspace_settings_btn(self, has_ws: bool, page_key: str) -> None:
        """Affiche ou masque le bouton 'Paramètres du dossier...' selon l'étape."""
        btn_ws = getattr(self, "btn_workspace_settings", None)
        if btn_ws is None:
            return
        if has_ws and page_key != "gate":
            if not btn_ws.winfo_manager():
                slaves = btn_ws.master.pack_slaves()
                if slaves:
                    btn_ws.pack(fill="x", before=next(iter(slaves)))
                else:
                    btn_ws.pack(fill="x")
        elif btn_ws.winfo_manager():
            btn_ws.pack_forget()

    def _refresh_shown_page_data(self, page_key: str, has_ws: bool) -> None:
        """Actualise les données dynamiques de l'étape affichée."""
        refresh_map: Dict[str, str] = {
            "gate": "_refresh_gate_workspace_panel",
            "documents": "_refresh_workspace_counters",
            "duplicates": "_refresh_duplicate_filter_list",
            "setup": "_refresh_contact_filter_list",
            "sms": "_refresh_sms_number_list",
            "chats": "_refresh_chat_filter_list",
            "run": "_refresh_dashboard_cards",
            "audit": "_refresh_audit_list",
            "export": "_update_export_mode_visibility",
            "deanon": "_sync_archived_deanon_files",
        }
        if page_key == "contacts_export":
            if not getattr(self, "contact_filter_items", None) and has_ws:
                ini_p: str = self.current_ini_var.get()  # type: ignore[attr-defined]
                ctrl = self.controller  # type: ignore[attr-defined]
                self.contact_filter_items = ctrl.load_contact_filter_items(ini_p)
            self._refresh_contacts_export_summary()  # type: ignore[attr-defined]
        elif page_key in refresh_map and hasattr(self, refresh_map[page_key]):
            getattr(self, refresh_map[page_key])()

    def _show_page(self, page_key: str) -> None:
        """Construit si nécessaire et affiche la page demandée."""
        blocked = {
            "gate",
            "documents",
            "duplicates",
            "setup",
            "contacts_export",
            "sms",
            "chats",
            "mode",
        }
        if getattr(self, "is_running", False) and page_key in blocked:
            if not messagebox.askyesno(
                "Traitement en cours",
                "Un traitement est en cours d'exécution.\n"
                "Voulez-vous l'arrêter pour revenir en arrière ?",
            ):
                return
            self._stop_current_job(force_kill=True)  # type: ignore[attr-defined]
        if not self._ensure_page_built(page_key):
            return
        for key, frame in self.pages.items():
            if key != page_key and frame.winfo_manager():
                frame.grid_remove()
        self.active_page_key = page_key
        self.pages[page_key].grid(row=0, column=0, sticky="nsew")
        if hasattr(self, "page_scroller"):
            self.page_scroller.reset_scroll()
        has_ws: bool = bool(self.current_ini_var.get())  # type: ignore[attr-defined]
        self._sync_header_and_sidebar(page_key)
        self._sync_workspace_settings_btn(has_ws, page_key)
        self._refresh_shown_page_data(page_key, has_ws)
