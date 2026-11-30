# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_navigation_mixin.py."""
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Dict, Set
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_gate_mixin import GuiGateMixin
from doc_anonymizer.gui_scroll_area import ScrollablePageContainer
from doc_anonymizer.gui_sidebar_mixin import GuiSidebarMixin
from doc_anonymizer.gui_widgets import (
    HAS_CTK, UI_COLORS, ctk, make_styled_button,
    register_scalable_font, scaled_size,
)


class GuiNavigationMixin(GuiGateMixin, GuiSidebarMixin):
    """Gère la structure visuelle, la barre de statut globale et la navigation."""

    PRE_RUN_STEPS: Set[str] = {
        "gate", "documents", "duplicates", "setup", "sms", "chats", "mode"
    }

    controller: Any
    current_ini_var: tk.StringVar
    active_ws_badge_var: tk.StringVar
    mode_badge_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str
    active_page_key: str
    pages: Dict[str, Any]
    nav_buttons: Dict[str, Any]
    nav_container: tk.Frame
    page_heading_var: tk.StringVar

    def _set_background_task(self, task_id: str, label: str = "") -> None:
        """Enregistre ou termine une tâche d'arrière-plan dans la barre globale."""
        tasks: Dict[str, str] = getattr(self, "_bg_tasks", {})
        self._bg_tasks = tasks
        if label:
            tasks[task_id] = label
        else:
            tasks.pop(task_id, None)
        self._refresh_global_bg_status()

    def _refresh_global_bg_status(self) -> None:
        """Met à jour la barre de statut globale d'arrière-plan sur toutes les pages."""
        bar_frame = getattr(self, "global_bg_frame", None)
        pbar = getattr(self, "global_bg_bar", None)
        lbl_var = getattr(self, "global_bg_var", None)
        if bar_frame is None or pbar is None or lbl_var is None:
            return
        tasks: Dict[str, str] = getattr(self, "_bg_tasks", {})
        if not tasks:
            try:
                pbar.stop()
                bar_frame.pack_forget()
            except tk.TclError:
                pass
            return
        ordered_labels: list[str] = list(tasks.values())
        lead_msg: str = next(iter(ordered_labels), "")
        extra: str = f" (+{len(ordered_labels) - 1} autre(s))" if len(ordered_labels) > 1 else ""
        lbl_var.set(f"Arrière-plan : {lead_msg}{extra}")
        if not bar_frame.winfo_manager():
            footer_ref = getattr(self, "main_footer", None)
            bar_frame.pack(fill="x", side="bottom", before=footer_ref) if footer_ref else bar_frame.pack(fill="x", side="bottom")
            pbar.start(12)
    def _confirm_abort_running_before_back(self, target_key: str) -> bool:
        """Bloque le retour sur une étape précédente pendant un traitement sauf annulation."""
        if not getattr(self, "is_running", False) or target_key not in self.PRE_RUN_STEPS:
            return True
        if not messagebox.askyesno(
            "Traitement en cours",
            "Une extraction ou anonymisation est actuellement en cours.\n\n"
            "Vous ne pouvez pas revenir aux étapes précédentes tant que la tâche n'est pas terminée.\n"
            "Voulez-vous ANNULER immédiatement la tâche en cours pour revenir en arrière ?",
        ):
            return False
        if hasattr(self, "_stop_current_job"):
            self._stop_current_job(force_kill=True)  # type: ignore[attr-defined]
        return True

    def _build_layout(self) -> None:
        """Construit la barre latérale, l'en-tête et le conteneur scrollable."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        shell = tk.Frame(self, bg=UI_COLORS["bg"])  # type: ignore[arg-type]
        shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(shell, bg=UI_COLORS["sidebar"], width=int(round(268 * max(1.0, _gw.UI_FONT_SCALE))))
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        brand_box = tk.Frame(self.sidebar, bg=UI_COLORS["sidebar"], padx=20, pady=22)
        brand_box.pack(fill="x")
        for txt, fg_c, sz, wt in (("ANONVAULT", "#60a5fa", 9, "bold"), ("Pièces protégées", "#ffffff", 14, "bold"), ("Santé • Famille • Prud'hommes", "#94a3b8", 8, "normal")):
            lbl = tk.Label(brand_box, text=txt, bg=UI_COLORS["sidebar"], fg=fg_c, font=("Segoe UI", scaled_size(sz), wt))
            lbl.pack(anchor="w")
            register_scalable_font(lbl, "Segoe UI", sz, wt)
        tk.Frame(self.sidebar, bg="#1e293b", height=1).pack(fill="x", padx=16, pady=(0, 12))
        self.nav_container = tk.Frame(self.sidebar, bg=UI_COLORS["sidebar"])
        self.nav_container.pack(fill="x")
        self._build_sidebar_shield(use_ctk)
        self._build_main_shell(shell, use_ctk)

    def _build_sidebar_shield(self, use_ctk: bool) -> None:
        """Construit le bandeau hors-ligne en bas de la barre latérale."""
        if use_ctk:
            card = ctk.CTkFrame(self.sidebar, fg_color="#111827", border_width=1, border_color="#1e293b", corner_radius=12)
            card.pack(side="bottom", fill="x", padx=14, pady=16)
            for txt, fg_c, wt, py in (("100 % HORS-LIGNE", "#34d399", "bold", (10, 0)), ("Aucun envoi vers le cloud.\nVos fichiers restent sur ce PC.", "#94a3b8", "normal", (2, 10))):
                lbl = ctk.CTkLabel(card, text=txt, text_color=fg_c, font=("Segoe UI", scaled_size(10), wt), justify="left")
                lbl.pack(anchor="w", padx=14, pady=py)
                register_scalable_font(lbl, "Segoe UI", 10, wt)
        else:
            box = tk.Frame(self.sidebar, bg="#111827", highlightbackground="#1e293b", highlightthickness=1, padx=14, pady=12)
            box.pack(side="bottom", fill="x", padx=14, pady=16)
            for txt, fg_c, wt in (("100 % HORS-LIGNE", "#34d399", "bold"), ("Aucun envoi vers le cloud.\nVos fichiers restent sur ce PC.", "#94a3b8", "normal")):
                lbl_tk = tk.Label(box, text=txt, bg="#111827", fg=fg_c, font=("Segoe UI", scaled_size(8), wt), justify="left")
                lbl_tk.pack(anchor="w")
                register_scalable_font(lbl_tk, "Segoe UI", 8, wt)
    def _build_main_shell(self, shell: tk.Frame, use_ctk: bool) -> None:
        """Construit l'en-tête, la barre de statut arrière-plan et le conteneur."""
        main_area = tk.Frame(shell, bg=UI_COLORS["bg"])
        main_area.pack(side="left", fill="both", expand=True)
        top_bar = tk.Frame(main_area, bg="#ffffff", padx=18, pady=10)
        top_bar.pack(fill="x")
        tk.Frame(main_area, bg=UI_COLORS["border"], height=1).pack(fill="x")
        rc = tk.Frame(top_bar, bg="#ffffff")
        rc.pack(side="right", padx=(10, 0))
        sr_lbl: str = "Revenir au mode standard" if _gw.SCREEN_READER_MODE else "Lecteur d'écran"
        sr_var: str = "primary" if _gw.SCREEN_READER_MODE else "secondary"
        self.btn_screen_reader = make_styled_button(rc, text=sr_lbl, command=self._toggle_screen_reader_mode, variant=sr_var)  # type: ignore[attr-defined]
        self.btn_screen_reader.pack(side="right", padx=(6, 0))
        self.btn_workspace_settings = make_styled_button(rc, text="Paramètres", command=self._open_workspace_settings_dialog, variant="secondary")  # type: ignore[attr-defined]
        self.btn_workspace_settings.pack(side="right", padx=(6, 0))
        make_styled_button(rc, text="Aide & Exports", command=self._show_export_guide_popup, variant="secondary").pack(side="right", padx=(6, 0))  # type: ignore[attr-defined]
        self.btn_font_up = make_styled_button(rc, text="A+", command=lambda: self._adjust_font_scale(0.1), variant="secondary")  # type: ignore[attr-defined]
        self.btn_font_up.pack(side="right", padx=(4, 0))
        self.btn_font_down = make_styled_button(rc, text="A-", command=lambda: self._adjust_font_scale(-0.1), variant="secondary")  # type: ignore[attr-defined]
        self.btn_font_down.pack(side="right", padx=(6, 0))
        if use_ctk:
            self.btn_font_up.configure(width=40)
            self.btn_font_down.configure(width=40)
        self._build_top_bar_titles(top_bar, rc)
        self._build_status_bars_and_pages(main_area)

    def _build_top_bar_titles(self, top_bar: tk.Frame, rc: tk.Frame) -> None:
        """Construit le titre dynamique et le badge du dossier actif."""
        tcol = tk.Frame(top_bar, bg="#ffffff")
        tcol.pack(side="left", fill="x", expand=True)
        self.page_heading_var = tk.StringVar(value="Engagement de relecture & Licence")
        self.lbl_page_heading = tk.Label(tcol, textvariable=self.page_heading_var, bg="#ffffff", fg=UI_COLORS["text"], font=("Segoe UI", scaled_size(11), "bold"), justify="left", anchor="w", wraplength=540)
        self.lbl_page_heading.pack(anchor="w", fill="x")
        register_scalable_font(self.lbl_page_heading, "Segoe UI", 11, "bold")
        lbl_ws = tk.Label(tcol, textvariable=self.active_ws_badge_var, bg="#f1f5f9", fg="#1e3a8a", font=("Segoe UI", scaled_size(9), "bold"), padx=8, pady=2)
        lbl_ws.pack(anchor="w", pady=(4, 0))
        register_scalable_font(lbl_ws, "Segoe UI", 9, "bold")
        top_bar.bind("<Configure>", lambda e: self.lbl_page_heading.configure(wraplength=max(360, (getattr(e, "width", 0) or top_bar.winfo_width()) - rc.winfo_reqwidth() - 48)) if (getattr(e, "width", 0) or top_bar.winfo_width()) > 200 else None)
    def _build_status_bars_and_pages(self, main_area: tk.Frame) -> None:
        """Installe le pied de page, la barre globale d'arrière-plan et les écrans."""
        tk.Frame(main_area, bg=UI_COLORS["border"], height=1).pack(fill="x", side="bottom")
        self.main_footer = tk.Frame(main_area, bg="#ffffff", height=30)
        self.main_footer.pack(fill="x", side="bottom")
        lbl_st = tk.Label(self.main_footer, textvariable=self.status_var, bg="#ffffff", fg=UI_COLORS["muted"], font=("Segoe UI", scaled_size(8)))
        lbl_st.pack(side="left", padx=20, pady=5)
        register_scalable_font(lbl_st, "Segoe UI", 8, "normal")

        self.global_bg_var = tk.StringVar(value="")
        self.global_bg_frame = tk.Frame(main_area, bg="#dbeafe", highlightbackground="#93c5fd", highlightthickness=1, padx=18, pady=4)
        self.global_bg_bar = ttk.Progressbar(self.global_bg_frame, mode="indeterminate", length=150)
        self.global_bg_bar.pack(side="left", padx=(0, 10))
        lbl_bg = tk.Label(self.global_bg_frame, textvariable=self.global_bg_var, bg="#dbeafe", fg="#1e3a8a", font=("Segoe UI", scaled_size(8), "bold"))
        lbl_bg.pack(side="left", fill="x")
        register_scalable_font(lbl_bg, "Segoe UI", 8, "bold")

        self.page_scroller = ScrollablePageContainer(main_area, bg_color=UI_COLORS["bg"], pad_x=22, pad_y=16)
        self.page_scroller.pack(fill="both", expand=True)
        self.content_container = self.page_scroller.inner
        for key in ("gate", "documents", "setup", "sms", "chats", "duplicates", "mode", "run", "audit", "export", "deanon"):
            self.pages[key] = tk.Frame(self.content_container, bg=UI_COLORS["bg"])
        for build_fn in (self._build_page_gate, self._build_page_documents, self._build_page_setup, self._build_page_sms, self._build_page_chats, self._build_page_duplicates, self._build_page_mode, self._build_page_run, self._build_page_audit, self._build_page_export, self._build_page_deanonymize):  # type: ignore[attr-defined]
            build_fn()

    def _show_page(self, key: str) -> None:
        """Affiche la page demandée en protégeant un traitement actif."""
        if key != "gate" and not self.current_ini_var.get():
            key = "gate"
        if key != getattr(self, "active_page_key", "") and not self._confirm_abort_running_before_back(key):
            return
        btn_cfg = getattr(self, "btn_workspace_settings", None)
        if btn_cfg is not None:
            if key == "gate" or not self.current_ini_var.get():
                btn_cfg.pack_forget()
            elif not btn_cfg.winfo_manager():
                btn_cfg.pack(side="right", padx=(6, 0), after=self.btn_screen_reader)
        exp_t: str = "Étape 7 — Générer le Pack Avocat Nominatif" if self.workflow_mode == "lawyer" else "Étape 8 — Récupérer les fichiers anonymisés & Requêtes IA"
        titles = {"gate": "Vigilance Humaine, Licence (GNU GPL v3) & Choix du Dossier", "documents": "Étape 1 — Déposer toutes mes pièces (contacts, SMS, chats et documents)", "duplicates": "Étape 1 bis — Fichiers identiques détectés (choisir les doublons à ignorer)", "setup": "Étape 2 — Vérifier les carnets détectés et sélectionner les contacts à garder", "sms": "Étape 3 — Vérifier les exports SMS détectés et filtrer les numéros", "chats": "Étape 4 — Vérifier les exports de messageries et sélectionner les conversations", "mode": "Étape 5 — Choisir votre objectif : Pré-analyse IA ou Dossier Avocat", "run": "Étape 6 — Extraction et traitement des documents", "audit": "Étape 7 — Vérifier les noms restants (Avant / Après)", "export": exp_t, "deanon": "Désanonymisation — Remettre les vraies identités dans l'analyse de l'IA"}
        self.active_page_key = key
        self._rebuild_sidebar_nav()
        self.page_heading_var.set(titles.get(key, ""))
        for k, frame in self.pages.items():
            frame.pack(fill="both", expand=True) if k == key else frame.pack_forget()
        if hasattr(self, "page_scroller"):
            self.page_scroller.reset_scroll()
        self._dispatch_page_activation(key)

    def _dispatch_page_activation(self, key: str) -> None:
        """Déclenche l'actualisation spécifique à la page activée."""
        if key == "gate":
            self._refresh_gate_workspace_panel()
        elif key == "documents":
            self._refresh_workspace_counters()  # type: ignore[attr-defined]
            self._trigger_silent_prewarm()  # type: ignore[attr-defined]
        elif key == "setup":
            self._update_setup_mode_visibility()
        elif key == "sms":
            self._refresh_sms_number_list()  # type: ignore[attr-defined]
        elif key == "chats":
            self._refresh_chat_filter_list()  # type: ignore[attr-defined]
        elif key == "duplicates":
            self._refresh_duplicate_filter_list()  # type: ignore[attr-defined]
        elif key == "run":
            self._refresh_dashboard_cards()  # type: ignore[attr-defined]
        elif key == "audit":
            self._refresh_audit_list()  # type: ignore[attr-defined]
        elif key == "export":
            self._update_export_mode_visibility()  # type: ignore[attr-defined]
        elif key == "deanon":
            self._sync_archived_deanon_files()  # type: ignore[attr-defined]

    def _set_workflow_mode(self, mode: str, navigate: bool = True) -> None:
        """Définit le mode de sortie (IA anonymisée ou Avocat nominatif)."""
        if not self.current_ini_var.get():
            self._show_page("gate")
            return
        self.workflow_mode = "lawyer" if mode == "lawyer" else "ia"
        self.mode_badge_var.set("Mode : Avocat (Nominatif)" if self.workflow_mode == "lawyer" else "Mode : IA (Anonymisé)")
        if navigate:
            self._show_page("run")

    def _quit_politely(self) -> None:
        """Affiche un message de confirmation et ferme proprement l'application."""
        messagebox.showinfo("Fermeture de l'application", "Merci de votre visite.\n\nAucun fichier n'a été lu ni modifié. L'application va maintenant se fermer.")
        self._on_close_requested()  # type: ignore[attr-defined]

    def _update_setup_mode_visibility(self) -> None:
        """Actualise la liste des contacts à l'affichage de l'étape 2."""
        self._refresh_contact_filter_list()  # type: ignore[attr-defined]
