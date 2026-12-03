# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_runner_mixin.py."""
import json
import os
import re
import subprocess
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, List, Optional
from doc_anonymizer.gui_ingest_mixin import GuiIngestMixin
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer


class GuiRunnerMixin(GuiIngestMixin):
    """Exécution des traitements en arrière-plan et suivi de progression."""

    PROGRESS_LINE_RE = re.compile(r"^\[(\d+)/(\d+)\]\s*Extrait\s*:\s*(.+)$")
    ANON_PROGRESS_RE = re.compile(r"^\[Anonymisation\s+(\d+)/(\d+)\]\s*(.+)$")
    STATS_LIVE_PREFIX = "[STATS_LIVE]"

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str
    is_running: bool
    current_proc: Any
    log_visible: bool
    _log_sanitizer: Optional[TechnicalLogSanitizer]

    def _get_log_sanitizer(self) -> TechnicalLogSanitizer:
        """Retourne le filtre d'anonymisation de logs synchronisé."""
        ini_path: str = self.current_ini_var.get()
        cached = getattr(self, "_log_sanitizer", None)
        if not isinstance(cached, TechnicalLogSanitizer) or cached.ini_path != ini_path:
            cached = TechnicalLogSanitizer(ini_path)
            self._log_sanitizer = cached
        return cached

    def _sanitize_technical_log(self, raw_text: str) -> str:
        """Masque toute donnée personnelle dans le journal technique."""
        return self._get_log_sanitizer().sanitize_line(raw_text)

    def _open_sms_exports_folder(self) -> None:
        """Ouvre le dossier des exports SMS de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            src_d: str = self.controller.resolve_workspace_paths(ini_path)["sources_dir"]
            sms_dir: str = os.path.join(src_d, "sms_exports")
            os.makedirs(sms_dir, exist_ok=True)
            self._open_path_in_os(sms_dir)
    def _open_chat_exports_folder(self) -> None:
        """Ouvre le dossier des exports de messageries de l'affaire active."""
        ini_path: str = self.current_ini_var.get()
        if ini_path:
            src_d: str = self.controller.resolve_workspace_paths(ini_path)["sources_dir"]
            chat_dir: str = os.path.join(src_d, "chat_exports")
            os.makedirs(chat_dir, exist_ok=True)
            self._open_path_in_os(chat_dir)

    def _toggle_log_panel(self) -> None:
        """Affiche ou masque le journal détaillé d'exécution."""
        self.log_visible = not self.log_visible
        if self.log_visible:
            self.log_text.pack(fill="both", expand=True, pady=(0, 8))  # type: ignore[attr-defined]
        else:
            self.log_text.pack_forget()  # type: ignore[attr-defined]

    def _apply_live_stats_line(self, stripped: str) -> bool:
        """Met à jour en direct les 5 tuiles depuis [STATS_LIVE]."""
        if not stripped.startswith(self.STATS_LIVE_PREFIX):
            return False
        raw_json: str = stripped[len(self.STATS_LIVE_PREFIX) :].strip()
        try:
            data = json.loads(raw_json)
        except (ValueError, json.JSONDecodeError):
            return True
        if isinstance(data, dict) and hasattr(self, "stat_vars"):
            for k in ("docs", "names", "coords", "ids", "locs"):
                if k in data and k in self.stat_vars:  # type: ignore[attr-defined]
                    self.stat_vars[k].set(str(int(data[k])))  # type: ignore[attr-defined]
        return True

    def _cancel_startup_progress_timer(self) -> None:
        """Annule le timer d'animation initiale de la barre de progression."""
        tid = getattr(self, "_startup_prog_after_id", None)
        if tid is not None and hasattr(self, "after_cancel"):
            try:
                self.after_cancel(tid)  # type: ignore[attr-defined]
            except (tk.TclError, ValueError):
                pass
        self._startup_prog_after_id = None

    def _tick_startup_progress(self) -> None:
        """Anime progressivement la barre (1 % -> 8 %) avant le premier fichier."""
        if not getattr(self, "is_running", False) or getattr(self, "_closing", False):
            self._startup_prog_after_id = None
            return
        cur_pct: int = int(getattr(self, "_startup_pct", 0))
        if cur_pct < 8:
            cur_pct += 1
            self._startup_pct = cur_pct
            if hasattr(self, "progress"):
                self.progress.configure(mode="determinate", maximum=100.0, value=float(cur_pct))  # type: ignore[attr-defined]
            if hasattr(self, "run_progress_label_var"):
                self.run_progress_label_var.set(f"Initialisation et inventaire des pièces : {cur_pct} %")  # type: ignore[attr-defined]
            if hasattr(self, "after"):
                self._startup_prog_after_id = self.after(180, self._tick_startup_progress)  # type: ignore[attr-defined]
        else:
            self._startup_prog_after_id = None
    def _sync_pipeline_bg_banner(self, summary: str) -> None:
        """N'affiche la bannière haute que si l'utilisateur a quitté l'écran Étape 6."""
        if not hasattr(self, "_set_background_task"):
            return
        on_run_page: bool = getattr(self, "active_page_key", "") == "run"
        self._set_background_task("pipeline_run", "" if on_run_page else summary)  # type: ignore[attr-defined]

    def _update_phase_progress_ui(
        self, phase_label: str, cur_i: int, tot_i: int, item_name: str
    ) -> None:
        """Synchronise la barre de progression, le libellé et la bannière."""
        self._cancel_startup_progress_timer()
        safe_item: str = self._sanitize_technical_log(item_name)
        pct: float = min(100.0, max(1.0, (cur_i / max(1, tot_i)) * 100.0))
        if hasattr(self, "progress"):
            self.progress.stop()  # type: ignore[attr-defined]
            self.progress.configure(mode="determinate", maximum=100.0, value=pct)  # type: ignore[attr-defined]
        if hasattr(self, "run_progress_label_var"):
            self.run_progress_label_var.set(  # type: ignore[attr-defined]
                f"{phase_label} : {int(round(pct))} % ({cur_i}/{tot_i}) — {safe_item}"
            )
        if getattr(self, "is_running", False):
            self._sync_pipeline_bg_banner(f"{phase_label} : {int(round(pct))} % ({cur_i}/{tot_i})")

    def _append_log(self, line: str) -> None:
        """Ajoute une ligne anonymisée au journal et met à jour l'état."""
        stripped: str = line.strip()
        if self._apply_live_stats_line(stripped):
            return
        safe_line: str = self._sanitize_technical_log(line)
        self.log_text.configure(state="normal")  # type: ignore[attr-defined]
        self.log_text.insert("end", safe_line + "\n")  # type: ignore[attr-defined]
        self.log_text.see("end")  # type: ignore[attr-defined]
        self.log_text.configure(state="disabled")  # type: ignore[attr-defined]
        m_ext = self.PROGRESS_LINE_RE.match(stripped)
        if m_ext:
            self._update_phase_progress_ui(
                "Extraction", int(m_ext.group(1)), int(m_ext.group(2)), m_ext.group(3).strip()
            )
            return
        m_anon = self.ANON_PROGRESS_RE.match(stripped)
        if m_anon:
            self._update_phase_progress_ui(
                "Anonymisation", int(m_anon.group(1)), int(m_anon.group(2)), m_anon.group(3).strip()
            )
            return
        if stripped and getattr(self, "is_running", False) and "SECONDE PASSE" in stripped:
            self._log_sanitizer = None
            if hasattr(self, "run_progress_label_var"):
                self.run_progress_label_var.set("Seconde passe d'anonymisation (contacts découverts)...")  # type: ignore[attr-defined]
            self._sync_pipeline_bg_banner("Seconde passe d'anonymisation...")

    def _open_discovered_contacts_review(self) -> None:
        """Ouvre l'étape 2 filtrée sur les contacts découverts."""
        if getattr(self, "is_running", False):
            return
        self._reviewing_discovered_contacts = True
        self._show_page("setup")  # type: ignore[attr-defined]
        if hasattr(self, "contact_filter_view_var"):
            self.contact_filter_view_var.set("Découverts")  # type: ignore[attr-defined]
            if hasattr(self, "tabs_contact_view") and hasattr(self.tabs_contact_view, "_refresh"):  # type: ignore[attr-defined]
                self.tabs_contact_view._refresh()  # type: ignore[attr-defined]
            self._on_contact_view_changed()  # type: ignore[attr-defined]
    def _confirm_and_reset_processing(self) -> None:
        """Demande confirmation puis purge les sorties et caches du dossier."""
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
            self.progress.configure(mode="determinate", value=0.0)  # type: ignore[attr-defined]
        if hasattr(self, "run_progress_label_var"):
            self.run_progress_label_var.set("Traitement réinitialisé — Prêt (0 %).")  # type: ignore[attr-defined]
        self._refresh_audit_list()  # type: ignore[attr-defined]
        self._refresh_dashboard_cards()
        self.status_var.set("Traitement réinitialisé (réglages et contacts conservés).")

    def _refresh_dashboard_cards(self) -> None:
        """Met à jour les indicateurs et libellés de l'écran de traitement."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        running: bool = bool(getattr(self, "is_running", False))
        stats = self.controller.load_dashboard_stats(ini_path)
        docs_val: int = int(stats.get("documents_traites", stats.get("documents_extraits", 0)))
        pairs = (
            ("docs", None),
            ("names", "noms_masques"),
            ("coords", "coordonnees_masquees"),
            ("ids", "identifiants_masques"),
            ("locs", "lieux_dates_masques"),
        )
        for k_ui, k_st in pairs:
            val_str: str = str(docs_val if k_st is None else int(stats.get(k_st, 0)))
            self.stat_vars[k_ui].set(val_str)  # type: ignore[attr-defined]
        zips = self.controller.detect_zip_files(ini_path)
        if zips:
            names_z: str = ", ".join(os.path.basename(z) for z in zips[:3])
            self.dash_zip_var.set(f"ATTENTION : {len(zips)} archive(s) .zip ({names_z}).")  # type: ignore[attr-defined]
            self.lbl_dash_zip.pack(anchor="w", fill="x", pady=(0, 6))  # type: ignore[attr-defined]
        else:
            self.lbl_dash_zip.pack_forget()  # type: ignore[attr-defined]
        self._refresh_dashboard_buttons(ini_path, running)
    def _refresh_dashboard_buttons(self, ini_path: str, running: bool) -> None:
        """Actualise l'état et la visibilité des boutons d'action à l'Étape 6."""
        from doc_anonymizer.gui_widgets import set_button_enabled_style
        has_cnt: bool = hasattr(self.controller, "count_discovered_contacts")
        disc_count: int = (
            self.controller.count_discovered_contacts(ini_path)
            if (not running and has_cnt)
            else 0
        )
        if hasattr(self, "btn_review_discovered"):
            if not running and disc_count > 0 and self.workflow_mode != "lawyer":
                self.btn_review_discovered.configure(text=f"Revoir les {disc_count} contacts découverts ->")  # type: ignore[attr-defined]
                self.btn_review_discovered.pack(anchor="w", pady=(0, 6))  # type: ignore[attr-defined]
            else:
                self.btn_review_discovered.pack_forget()  # type: ignore[attr-defined]
        if self.workflow_mode == "lawyer":
            self.btn_main_run.configure(text="Lancer l'extraction et le classement nominatif")  # type: ignore[attr-defined]
            self.btn_fast_reanon.pack_forget()  # type: ignore[attr-defined]
            self.btn_after_run_next.configure(text="Étape suivante : Pack Avocat Nominatif ->")  # type: ignore[attr-defined]
        else:
            self.btn_main_run.configure(text="Lancer l'extraction et l'anonymisation")  # type: ignore[attr-defined]
            self.btn_fast_reanon.pack(side="left", padx=(0, 8))  # type: ignore[attr-defined]
            self.btn_after_run_next.configure(text="Étape suivante : Vérifier les noms ->")  # type: ignore[attr-defined]
        if hasattr(self, "btn_after_run_next"):
            set_button_enabled_style(self.btn_after_run_next, not running, active_variant="primary")  # type: ignore[attr-defined]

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

    def _refresh_workspace_counters(self) -> None:
        """Actualise le tableau des sources et les compteurs de pièces."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        paths = self.controller.resolve_workspace_paths(ini_path)
        src_dir, c_dir = paths["sources_dir"], paths["input_contacts_dir"]
        sms_dir, chat_dir = os.path.abspath(os.path.join(src_dir, "sms_exports")), os.path.abspath(os.path.join(src_dir, "chat_exports"))
        raw_docs_count = sms_count = chats_count = 0
        if os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                vis_cnt: int = sum(1 for fn in files if not fn.startswith("."))
                abs_r: str = os.path.abspath(root_p)
                if abs_r.startswith(sms_dir):
                    sms_count += vis_cnt
                elif abs_r.startswith(chat_dir):
                    chats_count += vis_cnt
                else:
                    raw_docs_count += vis_cnt
        linked_files, missing_links = self.controller.expand_linked_files(ini_path)
        if hasattr(self, "links_tree"):
            for iid in self.links_tree.get_children():  # type: ignore[attr-defined]
                self.links_tree.delete(iid)  # type: ignore[attr-defined]
            self.links_tree.tag_configure("ok", background="#ecfdf5", foreground="#065f46")  # type: ignore[attr-defined]
            self.links_tree.tag_configure("missing", background="#fef2f2", foreground="#991b1b")  # type: ignore[attr-defined]
            for idx, it in enumerate(self.controller.list_linked_sources(ini_path)):
                full_p: str = str(it.get("path") or "")
                exists: bool = os.path.exists(full_p)
                self.links_tree.insert("", "end", iid=str(idx), values=("✓ Actif" if exists else "✕ Déconnecté", str(it.get("storage") or "Local"), os.path.basename(full_p.rstrip("\\/")) or full_p, full_p), tags=("ok" if exists else "missing",))  # type: ignore[attr-defined]
        contacts_count: int = len([fn for fn in os.listdir(c_dir) if not fn.startswith(".") and fn.lower().endswith((".csv", ".vcf"))]) if os.path.isdir(c_dir) else 0
        total_count: int = raw_docs_count + sms_count + chats_count + contacts_count + len(linked_files)
        missing_note: str = f" • {len(missing_links)} support(s) débranché(s)" if missing_links else ""
        self.docs_summary_var.set(f"Pièces de l'affaire : {total_count} fichier(s) ({raw_docs_count} interne(s), {len(linked_files)} référencé(s), {contacts_count} carnet(s), {sms_count} SMS, {chats_count} chat(s){missing_note}).")  # type: ignore[attr-defined]
        zips = self.controller.detect_zip_files(ini_path)
        if zips:
            self.zip_warning_var.set(f"ATTENTION — ARCHIVE .ZIP DÉTECTÉE : {', '.join(os.path.basename(z) for z in zips[:4])}.\nPar sécurité, les archives .zip ne sont jamais décompressées automatiquement. Veuillez faire un clic droit -> Extraire tout avant de continuer.")  # type: ignore[attr-defined]
            if getattr(self, "lbl_zip_warning", None) is not None:
                self.lbl_zip_warning.pack(anchor="w", fill="x", pady=(8, 0))  # type: ignore[attr-defined]
        elif hasattr(self, "lbl_zip_warning"):
            self.lbl_zip_warning.pack_forget()  # type: ignore[attr-defined]
    def _set_buttons_state(self, enabled: bool) -> None:
        """Active ou désactive les boutons de lancement et d'arrêt."""
        from doc_anonymizer.gui_widgets import set_button_enabled_style
        set_button_enabled_style(self.btn_main_run, enabled, active_variant="primary")  # type: ignore[attr-defined]
        set_button_enabled_style(self.btn_fast_reanon, enabled, active_variant="secondary")  # type: ignore[attr-defined]
        if hasattr(self, "btn_reset_processing"):
            set_button_enabled_style(self.btn_reset_processing, enabled, active_variant="danger_soft")  # type: ignore[attr-defined]
        set_button_enabled_style(self.btn_stop, not enabled, active_variant="danger")  # type: ignore[attr-defined]
        if hasattr(self, "btn_after_run_next"):
            set_button_enabled_style(self.btn_after_run_next, enabled, active_variant="primary")  # type: ignore[attr-defined]
        if not enabled and hasattr(self, "btn_review_discovered"):
            self.btn_review_discovered.pack_forget()  # type: ignore[attr-defined]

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
            messagebox.showwarning("Dossier requis", "Ouvrez d'abord un dossier à l'étape 0.")
            return
        if self.is_running:
            return
        self.controller.auto_organize_dropped_files(ini_path)
        self._log_sanitizer = None
        self.is_running = True
        self._set_buttons_state(False)
        self._cancel_startup_progress_timer()
        self._startup_pct: int = 1
        self.progress.configure(mode="determinate", maximum=100.0, value=1.0)  # type: ignore[attr-defined]
        if hasattr(self, "run_progress_label_var"):
            self.run_progress_label_var.set("Initialisation et inventaire des pièces : 1 %")  # type: ignore[attr-defined]
        self._show_page("run")  # type: ignore[attr-defined]
        self._sync_pipeline_bg_banner("Initialisation : 1 %")
        self.status_var.set("Les compteurs évoluent en direct — cliquez sur « Arrêter » pour interrompre.")
        if hasattr(self, "after"):
            self._startup_prog_after_id = self.after(180, self._tick_startup_progress)  # type: ignore[attr-defined]
        cmd_list: List[List[str]] = [self.controller.build_cli_command(ini_path, mode)]
        threading.Thread(target=self._run_cli_worker, args=(cmd_list, mode, go_export_after), daemon=True).start()

    def _run_cli_worker(self, cmds: List[List[str]], mode: str, go_export_after: bool) -> None:
        """Exécute les commandes CLI dans un thread secondaire."""
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
        cflags: int = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        ret: int = 0
        safe_call = lambda fn, *a: self.after(0, fn, *a) if not getattr(self, "_closing", False) else None  # type: ignore[attr-defined]
        for cmd in cmds:
            if getattr(self, "_closing", False):
                break
            safe_call(self._append_log, "Exécution de la commande : " + " ".join(cmd))
            proc = subprocess.Popen(cmd, cwd=self.controller.root_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=cflags)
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

    def _on_job_finished(self, return_code: int, mode: str, go_export_after: bool = False) -> None:
        """Finalise l'état de l'interface à l'issue du traitement CLI."""
        if getattr(self, "_closing", False):
            return
        self._cancel_startup_progress_timer()
        if hasattr(self, "_set_background_task"):
            self._set_background_task("pipeline_run", "")  # type: ignore[attr-defined]
        self._log_sanitizer = None
        self.progress.stop()  # type: ignore[attr-defined]
        self.progress.configure(mode="determinate", value=100 if return_code == 0 else 0)  # type: ignore[attr-defined]
        if hasattr(self, "run_progress_label_var"):
            self.run_progress_label_var.set("100 % — Traitement terminé." if return_code == 0 else "Traitement interrompu.")  # type: ignore[attr-defined]
        self.is_running = False
        self._set_buttons_state(True)
        self._refresh_audit_list()  # type: ignore[attr-defined]
        self._refresh_dashboard_cards()
        if return_code == 0:
            self.status_var.set("Traitement terminé avec succès.")
            if go_export_after or mode == "extract_only":
                self._show_page("export")  # type: ignore[attr-defined]
            elif mode in {"full", "full_with_contacts", "anonymize_only", "reset_anonymize_only"}:
                disc_cnt: int = self.controller.count_discovered_contacts(self.current_ini_var.get()) if hasattr(self.controller, "count_discovered_contacts") else 0
                if disc_cnt > 0 and mode in {"full", "full_with_contacts"}:
                    self.status_var.set(f"Traitement terminé • {disc_cnt} contact(s) découvert(s) à vérifier.")
                has_audit: bool = bool(self.controller.load_audit_candidates(self.current_ini_var.get()))
                self._show_page("audit" if has_audit else "export")  # type: ignore[attr-defined]
        else:
            self.status_var.set(f"Le traitement s'est arrêté (code {return_code}).")
