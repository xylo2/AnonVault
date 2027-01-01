# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Suivi de progression monotone, slots workers et compteurs (Étape 6)."""

import re
import tkinter as tk
from typing import Any, Optional
from doc_anonymizer.gui_batch_summary_helper import (
    apply_batch_summary_payload,
    handle_batch_summary_line,
    sync_batch_summary_from_disk,
)
from doc_anonymizer.gui_run_page_builder import (
    update_run_progress_visual,
    update_run_worker_slots,
)
from doc_anonymizer.gui_runner_progress_helpers import (
    append_log_to_widget,
    apply_live_stats_line,
    apply_worker_slots_line,
)
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer


class GuiRunnerProgressMixin:
    """Gère la barre monotone, les emplacements threads et le journal."""

    INVENTORY_LINE_RE = re.compile(r"^Inventaire\s*:\s*(\d+)\s*fichier\(s\)")
    READING_LINE_RE = re.compile(r"^\[(\d+)/(\d+)\]\s*Lecture en cours\s*:\s*(.+)$")
    READING_DETAIL_PREFIX = "[Lecture détail]"
    PROGRESS_LINE_RE = re.compile(r"^\[(\d+)/(\d+)\]\s*Extrait\s*:\s*(.+)$")
    ANON_PROGRESS_RE = re.compile(r"^\[Anonymisation\s+(\d+)/(\d+)\]\s*(.+)$")
    STATS_LIVE_PREFIX = "[STATS_LIVE]"
    WORKER_SLOTS_PREFIX = "[WORKER_SLOTS]"

    controller: Any
    current_ini_var: tk.StringVar
    workflow_mode: str
    is_running: bool
    log_visible: bool
    _log_sanitizer: Optional[TechnicalLogSanitizer]

    def _ensure_run_page_ready(self) -> None:
        """Garantit que les widgets de l'Étape 6 sont construits."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("run")  # type: ignore[attr-defined]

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

    def _set_run_progress_visual(
        self, badge: str, detail: str, pct: int, state: str = "running"
    ) -> None:
        """Met à jour le bandeau d'avancement monotone de l'Étape 6."""
        if state == "idle":
            self._last_run_pct = 0
            self._last_run_phase = ""
        elif state == "done":
            self._last_run_pct = 100
        else:
            prev_pct: int = int(getattr(self, "_last_run_pct", 0))
            if badge == getattr(self, "_last_run_phase", ""):
                pct = max(prev_pct, int(pct))
            self._last_run_pct = int(pct)
            self._last_run_phase = badge
        if state in ("idle", "done"):
            update_run_worker_slots(self, dict())
        update_run_progress_visual(self, badge, detail, pct, state=state)

    def _toggle_log_panel(self) -> None:
        """Affiche ou masque le journal détaillé d'exécution."""
        self._ensure_run_page_ready()
        self.log_visible = not bool(getattr(self, "log_visible", False))
        log_widget = getattr(self, "log_text", None)
        if log_widget is not None:
            if self.log_visible:
                log_widget.pack(fill="both", expand=True, pady=(0, 8))
            else:
                log_widget.pack_forget()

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
        self._ensure_run_page_ready()
        cur_pct: int = int(getattr(self, "_startup_pct", 0))
        if cur_pct < 8:
            cur_pct += 1
            self._startup_pct = cur_pct
            prog = getattr(self, "progress", None)
            if prog is not None:
                prog.configure(mode="determinate", maximum=100.0, value=float(cur_pct))
            self._set_run_progress_visual(
                "INVENTAIRE",
                f"Initialisation et inventaire des pièces : {cur_pct} %",
                cur_pct,
                state="running",
            )
            if hasattr(self, "after"):
                self._startup_prog_after_id = self.after(
                    180, self._tick_startup_progress
                )  # type: ignore[attr-defined]
        else:
            self._startup_prog_after_id = None

    def _sync_pipeline_bg_banner(self, summary: str) -> None:
        """N'affiche la bannière haute que si l'utilisateur a quitté l'Étape 6."""
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            on_run_page: bool = getattr(self, "active_page_key", "") == "run"
            bg_fn("pipeline_run", "" if on_run_page else summary)

    def _update_phase_progress_ui(
        self,
        phase_label: str,
        cur_i: int,
        tot_i: int,
        item_name: str,
        in_flight: bool = False,
    ) -> None:
        """Synchronise la barre monotone par phase, le libellé et la bannière."""
        self._ensure_run_page_ready()
        self._cancel_startup_progress_timer()
        safe_item: str = self._sanitize_technical_log(item_name)
        done_i: int = max(0, cur_i - 1) if in_flight else cur_i
        pct_int: int = int(
            round(min(100.0, max(1.0, (done_i / max(1, tot_i)) * 100.0)))
        )
        if phase_label.upper() == getattr(self, "_last_run_phase", ""):
            pct_int = max(int(getattr(self, "_last_run_pct", 0)), pct_int)
        prog = getattr(self, "progress", None)
        if prog is not None:
            prog.stop()
            prog.configure(mode="determinate", maximum=100.0, value=float(pct_int))
        self._set_run_progress_visual(
            phase_label.upper(),
            f"{phase_label} : {pct_int} % ({cur_i}/{tot_i}) — {safe_item}",
            pct_int,
            state="running",
        )
        if getattr(self, "is_running", False):
            self._sync_pipeline_bg_banner(
                f"{phase_label} : {pct_int} % ({cur_i}/{tot_i})"
            )

    def _handle_log_progress_match(self, stripped: str) -> bool:
        """Traite les motifs d'inventaire, lecture, extraction et passe 2."""
        if m_inv := self.INVENTORY_LINE_RE.match(stripped):
            self._cancel_startup_progress_timer()
            self._set_run_progress_visual(
                "INVENTAIRE",
                f"Inventaire terminé : {m_inv.group(1)} fichier(s) à analyser...",
                8,
            )
            return True
        for regex, label, flight in (
            (self.READING_LINE_RE, "Lecture", True),
            (self.PROGRESS_LINE_RE, "Extraction", False),
            (self.ANON_PROGRESS_RE, "Anonymisation", False),
        ):
            if match := regex.match(stripped):
                self._update_phase_progress_ui(
                    label,
                    int(match.group(1)),
                    int(match.group(2)),
                    match.group(3).strip(),
                    in_flight=flight,
                )
                return True
        if (
            stripped
            and getattr(self, "is_running", False)
            and "SECONDE PASSE" in stripped
        ):
            self._log_sanitizer = None
            self._set_run_progress_visual(
                "2DE PASSE",
                "Finalisation : Seconde passe d'anonymisation (contacts découverts)...",
                95,
            )
            self._sync_pipeline_bg_banner("Seconde passe d'anonymisation...")
            return True
        return False

    def _append_log(self, line: str) -> None:
        """Ajoute une ligne anonymisée au journal et met à jour l'état."""
        self._ensure_run_page_ready()
        stripped: str = line.strip()
        if handle_batch_summary_line(self, stripped):
            return
        if apply_worker_slots_line(self, stripped, self.WORKER_SLOTS_PREFIX):
            return
        if apply_live_stats_line(self, stripped, self.STATS_LIVE_PREFIX):
            return
        if stripped.startswith(self.READING_DETAIL_PREFIX):
            detail: str = self._sanitize_technical_log(
                stripped[len(self.READING_DETAIL_PREFIX) :].strip()
            )
            self._set_run_progress_visual(
                "LECTURE", f"Lecture : {detail}", int(getattr(self, "_last_run_pct", 8))
            )
            return
        append_log_to_widget(self, self._sanitize_technical_log(line))
        self._handle_log_progress_match(stripped)

    def _refresh_dashboard_cards(self) -> None:
        """Met à jour instantanément les indicateurs sans blocage disque."""
        self._ensure_run_page_ready()
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        running: bool = bool(getattr(self, "is_running", False))
        stats = self.controller.load_dashboard_stats(ini_path)
        docs_val: int = int(
            stats.get("documents_traites", stats.get("documents_extraits", 0))
        )
        stat_map = getattr(self, "stat_vars", None)
        if isinstance(stat_map, dict):
            for k_ui, k_st in (
                ("docs", None),
                ("names", "noms_masques"),
                ("coords", "coordonnees_masquees"),
                ("ids", "identifiants_masques"),
                ("locs", "lieux_dates_masques"),
            ):
                if k_ui in stat_map:
                    stat_map[k_ui].set(
                        str(docs_val if k_st is None else int(stats.get(k_st, 0)))
                    )
        if not running and docs_val > 0:
            self._set_run_progress_visual(
                "TERMINÉ",
                f"Dernier traitement : {docs_val} document(s) traité(s).",
                100,
                state="done",
            )
            sync_batch_summary_from_disk(self, ini_path)
        elif not running:
            self._set_run_progress_visual(
                "PRÊT", "Prêt à démarrer (0 %).", 0, state="idle"
            )
            apply_batch_summary_payload(self, dict())
        if hasattr(self, "_refresh_dashboard_buttons"):
            self._refresh_dashboard_buttons(ini_path, running)
        if not running and hasattr(self, "_schedule_discovered_contacts_check"):
            self._schedule_discovered_contacts_check(ini_path, stats)
