# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Exécution des traitements en arrière-plan et navigation post-traitement."""

import os
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, List, Optional
from doc_anonymizer.gui_batch_preset_mixin import GuiBatchPresetMixin
from doc_anonymizer.gui_ingest_mixin import GuiIngestMixin
from doc_anonymizer.gui_runner_progress_mixin import GuiRunnerProgressMixin
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer


class GuiRunnerMixin(GuiBatchPresetMixin, GuiRunnerProgressMixin, GuiIngestMixin):
    """Exécution des traitements en arrière-plan et suivi de progression."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str
    is_running: bool
    current_proc: Any
    log_visible: bool
    _log_sanitizer: Optional[TechnicalLogSanitizer]

    def _open_sms_exports_folder(self) -> None:
        """Ouvre le dossier des exports SMS de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            paths = self.controller.resolve_workspace_paths(ini_path)
            sms_dir: str = os.path.join(paths["sources_dir"], "sms_exports")
            os.makedirs(sms_dir, exist_ok=True)
            self._open_path_in_os(sms_dir)

    def _open_chat_exports_folder(self) -> None:
        """Ouvre le dossier des exports de messageries de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            paths = self.controller.resolve_workspace_paths(ini_path)
            chat_dir: str = os.path.join(paths["sources_dir"], "chat_exports")
            os.makedirs(chat_dir, exist_ok=True)
            self._open_path_in_os(chat_dir)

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
        self._ensure_run_page_ready()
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
        self._refresh_dashboard_cards()
        self.status_var.set("Traitement réinitialisé (réglages et contacts conservés).")

    def _refresh_dashboard_buttons(self, ini_path: str, running: bool) -> None:
        """Actualise l'état et la visibilité des boutons d'action à l'Étape 6."""
        from doc_anonymizer.gui_widgets import set_button_enabled_style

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
            self._sync_batch_preset_from_ini(ini_path)
            if row_preset is not None:
                row_preset.pack(before=btn_main.master, fill="x", pady=(0, 8))
            btn_main.configure(text="Lancer l'extraction et l'anonymisation")
            btn_reanon.pack(side="left", padx=(0, 8))
            btn_next.configure(text="Étape suivante : Vérifier les noms ->")
        set_button_enabled_style(btn_next, not running, active_variant="primary")

    def _start_primary_workflow_job(self) -> None:
        """Lance le traitement principal selon le mode choisi."""
        is_lawyer: bool = self.workflow_mode == "lawyer"
        mode_name: str = "extract_only" if is_lawyer else "full_with_contacts"
        self._start_job(mode_name, go_export_after=is_lawyer)

    def _go_to_step_after_run(self) -> None:
        """Navigue vers l'étape suivant l'exécution."""
        if not getattr(self, "is_running", False):
            target_p: str = "export" if self.workflow_mode == "lawyer" else "audit"
            self._show_page(target_p)  # type: ignore[attr-defined]

    def _set_buttons_state(self, enabled: bool) -> None:
        """Active ou désactive les boutons de lancement et d'arrêt."""
        from doc_anonymizer.gui_widgets import set_button_enabled_style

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

    def _stop_current_job(self, force_kill: bool = False) -> None:
        """Interrompt proprement ou immédiatement le processus CLI en cours."""
        proc = getattr(self, "current_proc", None)
        if proc is not None and (force_kill or proc.poll() is None):
            try:
                proc.terminate()
                if force_kill:
                    proc.kill()
            except Exception:
                pass
            if force_kill:
                self.current_proc = None
        if force_kill:
            self._cancel_startup_progress_timer()
            self.is_running = False
            if hasattr(self, "progress"):
                self.progress.stop()  # type: ignore[attr-defined]
            if hasattr(self, "_set_background_task"):
                self._set_background_task("pipeline_run", "")  # type: ignore[attr-defined]
            self._set_buttons_state(True)
            self._refresh_dashboard_cards()
            self.status_var.set("Traitement interrompu par l'utilisateur.")
        else:
            self.status_var.set("Arrêt demandé par l'utilisateur...")

    def _start_job(self, mode: str, go_export_after: bool = False) -> None:
        """Exécute le traitement CLI en arrière-plan sans figer l'interface."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            messagebox.showwarning(
                "Dossier requis", "Ouvrez d'abord un dossier à l'étape 0."
            )
            return
        if self.is_running:
            return
        self._ensure_run_page_ready()
        self.controller.auto_organize_dropped_files(ini_path)
        self._log_sanitizer = None
        self.is_running = True
        self._set_buttons_state(False)
        self._cancel_startup_progress_timer()
        self._startup_pct: int = 1
        prog = self.progress  # type: ignore[attr-defined]
        prog.configure(mode="determinate", maximum=100.0, value=1.0)
        lbl_var = getattr(self, "run_progress_label_var", None)
        if lbl_var is not None:
            lbl_var.set("Initialisation et inventaire des pièces : 1 %")
        self._show_page("run")  # type: ignore[attr-defined]
        self._sync_pipeline_bg_banner("Initialisation : 1 %")
        self.status_var.set(
            "Les compteurs évoluent en direct — cliquez sur « Arrêter » pour"
            " interrompre."
        )
        if hasattr(self, "after"):
            self._startup_prog_after_id = self.after(180, self._tick_startup_progress)  # type: ignore[attr-defined]
        cmd_list: List[List[str]] = [self.controller.build_cli_command(ini_path, mode)]
        threading.Thread(
            target=self._run_cli_worker,
            args=(cmd_list, mode, go_export_after),
            daemon=True,
        ).start()

    def _run_cli_worker(
        self, cmds: List[List[str]], mode: str, go_export_after: bool
    ) -> None:
        """Exécute les commandes CLI dans un thread secondaire."""
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        cflags: int = (
            getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        )
        ret: int = 0
        safe_call = lambda fn, *a: (
            self.after(0, fn, *a) if not getattr(self, "_closing", False) else None
        )  # type: ignore[attr-defined]
        for cmd in cmds:
            if getattr(self, "_closing", False):
                break
            safe_call(self._append_log, "Exécution de la commande : " + " ".join(cmd))
            proc = subprocess.Popen(
                cmd,
                cwd=self.controller.root_dir,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=cflags,
            )
            self.current_proc = proc
            if proc.stdout:
                for raw_ln in proc.stdout:
                    if getattr(self, "_closing", False):
                        break
                    if raw_ln.strip():
                        safe_call(self._append_log, raw_ln.rstrip("\r\n"))
            ret, self.current_proc = proc.wait(), None
            if ret != 0 or getattr(self, "_closing", False):
                break
        safe_call(self._on_job_finished, ret, mode, go_export_after)

    def _route_after_job_success(self, mode: str, go_export_after: bool) -> None:
        """Aiguille l'utilisateur vers l'écran suivant après un traitement réussi."""
        if go_export_after or mode == "extract_only":
            self._show_page("export")  # type: ignore[attr-defined]
            return
        if mode not in {
            "full",
            "full_with_contacts",
            "anonymize_only",
            "reset_anonymize_only",
        }:
            return
        ini_p: str = self.current_ini_var.get()
        disc_cnt: int = (
            self.controller.count_discovered_contacts(ini_p)
            if hasattr(self.controller, "count_discovered_contacts")
            else 0
        )
        if disc_cnt > 0 and mode in {"full", "full_with_contacts"}:
            self.status_var.set(
                f"Traitement terminé • {disc_cnt} contact(s) découvert(s) à vérifier."
            )
        has_audit: bool = bool(self.controller.load_audit_candidates(ini_p))
        self._show_page("audit" if has_audit else "export")  # type: ignore[attr-defined]

    def _on_job_finished(
        self, return_code: int, mode: str, go_export_after: bool = False
    ) -> None:
        """Finalise l'état de l'interface à l'issue du traitement CLI."""
        if getattr(self, "_closing", False):
            return
        self._cancel_startup_progress_timer()
        if hasattr(self, "_set_background_task"):
            self._set_background_task("pipeline_run", "")  # type: ignore[attr-defined]
        self._log_sanitizer = None
        if hasattr(self, "progress"):
            prog = self.progress  # type: ignore[attr-defined]
            prog.stop()
            prog.configure(mode="determinate", value=100 if return_code == 0 else 0)
        lbl_var = getattr(self, "run_progress_label_var", None)
        if lbl_var is not None:
            lbl_var.set(
                "100 % — Traitement terminé."
                if return_code == 0
                else "Traitement interrompu."
            )
        self.is_running = False
        self._set_buttons_state(True)
        self._refresh_audit_list()  # type: ignore[attr-defined]
        self._refresh_dashboard_cards()
        if return_code == 0:
            self.status_var.set("Traitement terminé avec succès.")
            self._route_after_job_success(mode, go_export_after)
        else:
            self.status_var.set(f"Le traitement s'est arrêté (code {return_code}).")
