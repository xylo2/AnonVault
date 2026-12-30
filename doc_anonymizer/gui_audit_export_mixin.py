# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant l'audit résiduel (Étape 7) et le relais vers les exports."""

import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Callable, Dict, List, Optional, Tuple
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.gui_audit_loader import (
    build_initial_audit_rows,
    compute_exact_audit_rows,
    load_audit_counts_map,
    start_audit_bg_recount,
)
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_dialogs import BeforeAfterPreviewDialog
from doc_anonymizer.gui_lawyer_pack_mixin import GuiLawyerPackMixin


class GuiAuditExportMixin(GuiLawyerPackMixin, GuiDeanonActionsMixin):
    """Mixin gérant l'audit résiduel, les requêtes IA et le Pack Avocat."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str

    def _load_audit_counts_map(self, ini_path: str) -> Dict[str, int]:
        """Charge les compteurs d'occurrences depuis .anonymization_state.json."""
        paths = self.controller.resolve_workspace_paths(ini_path)
        return load_audit_counts_map(paths)

    def _apply_exact_audit_counts(self, exact_rows: List[Tuple[str, str, str]]) -> None:
        """Met à jour la colonne OCC. des lignes encore présentes dans le tableau."""
        tree = getattr(self, "audit_tree", None)
        if tree is None:
            return
        occ_by_cand: Dict[str, str] = {
            cand.lower(): occ_lbl for occ_lbl, cand, _ in exact_rows
        }
        for iid in tree.get_children():
            vals = list(tree.item(iid, "values"))
            if len(vals) >= 3:
                new_occ = occ_by_cand.get(str(vals[1]).strip().lower())
                if new_occ and new_occ != vals[0]:
                    vals[0] = new_occ
                    tree.item(iid, values=tuple(vals))

    def _refresh_audit_list(self, keep_index: int = 0) -> None:
        """Actualise le tableau des noms propres résiduels sans bloquer l'UI."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("audit")  # type: ignore[attr-defined]
        tree = self.audit_tree  # type: ignore[attr-defined]
        for item in tree.get_children():
            tree.delete(item)
        self.audit_alias_edit_var.set("")  # type: ignore[attr-defined]
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        paths = self.controller.resolve_workspace_paths(ini_path)
        candidates = self.controller.load_audit_candidates(ini_path)
        counts_map: Dict[str, int] = load_audit_counts_map(paths)
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            rows = compute_exact_audit_rows(paths, candidates, counts_map)
        else:
            rows = build_initial_audit_rows(candidates, counts_map)
        for row_vals in rows:
            tree.insert("", "end", values=row_vals)
        self._sync_audit_selection_and_count(keep_index)
        if hasattr(self, "status_var"):
            self.status_var.set(
                f"Contrôle qualité : {len(rows)} candidat(s) chargé(s)."
            )
        if not is_sync and candidates:
            start_audit_bg_recount(self, ini_path, paths, candidates, counts_map)

    def _sync_audit_selection_and_count(self, keep_index: int = 0) -> None:
        """Met à jour le compteur affiché et sélectionne la ligne suivante."""
        tree = self.audit_tree  # type: ignore[attr-defined]
        children = tree.get_children()
        self.audit_count_var.set(  # type: ignore[attr-defined]
            (
                f"{len(children)} élément(s) à vérifier (Entrée = Aperçu, M ="
                " Valider remplacement, I = Ignorer)."
            )
        )
        if children:
            next_iid = children[min(max(0, keep_index), len(children) - 1)]
            tree.selection_set(next_iid)
            tree.focus(next_iid)
            self._on_audit_row_selected()
        else:
            self.audit_alias_edit_var.set("")  # type: ignore[attr-defined]

    def _select_all_audit_rows(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes du tableau d'audit (Ctrl+A)."""
        children = self.audit_tree.get_children()  # type: ignore[attr-defined]
        if children:
            self.audit_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _get_selected_audit_pairs(self) -> List[Tuple[str, str, int]]:
        """Retourne toutes les paires (candidat, alias, index) sélectionnées."""
        tree = self.audit_tree  # type: ignore[attr-defined]
        sel = tree.selection()
        if not sel:
            return []
        children: List[str] = list(tree.get_children())
        pairs: List[Tuple[str, str, int]] = []
        for iid in sel:
            row_idx: int = children.index(iid) if iid in children else 0
            vals = tuple(tree.item(iid, "values"))
            if len(vals) >= 3:
                _, cand_txt, alias_txt = vals[:3]
                pairs.append((str(cand_txt).strip(), str(alias_txt).strip(), row_idx))
            elif len(vals) == 2:
                cand_txt, alias_txt = vals
                pairs.append((str(cand_txt).strip(), str(alias_txt).strip(), row_idx))
        return pairs

    def _get_selected_audit_pair(self) -> Optional[Tuple[str, str, int]]:
        """Retourne la première paire sélectionnée dans le tableau d'audit."""
        pairs = self._get_selected_audit_pairs()
        return next(iter(pairs), None)

    def _on_audit_row_selected(self, _event: object = None) -> None:
        """Pré-remplit le champ d'alias lorsqu'une seule ligne est sélectionnée."""
        pairs = self._get_selected_audit_pairs()
        if len(pairs) == 1:
            cand_txt, alias_txt, _ = next(iter(pairs))
            resolved: str = alias_txt or AuditAndStateManager.build_default_audit_alias(
                cand_txt
            )
            self.audit_alias_edit_var.set(resolved)  # type: ignore[attr-defined]
        elif len(pairs) > 1:
            self.audit_alias_edit_var.set("")  # type: ignore[attr-defined]

    def _open_before_after_preview(self) -> None:
        """Ouvre l'aperçu Avant / Après pour la ligne d'audit active."""
        pair = self._get_selected_audit_pair()
        if pair is None:
            messagebox.showinfo(
                "Sélection requise", "Cliquez d'abord sur une ligne du tableau."
            )
            return
        cand_txt, default_alias, _ = pair
        edit_var = self.audit_alias_edit_var  # type: ignore[attr-defined]
        alias_txt: str = edit_var.get().strip() or default_alias
        ini_path: str = self.current_ini_var.get()
        paths = self.controller.resolve_workspace_paths(ini_path)
        occs = AuditReviewService.load_audit_occurrences(
            paths, cand_txt, alias=alias_txt
        )
        BeforeAfterPreviewDialog(
            self,
            cand_txt,
            alias_txt,
            occs,  # type: ignore[arg-type]
            on_approve=self._approve_selected_audit,
            on_exclude=self._exclude_selected_audit,
        )

    def _remove_selected_audit_rows_immediately(self, first_idx: int) -> None:
        """Retire immédiatement les lignes traitées du tableau sans rescan disque."""
        tree = self.audit_tree  # type: ignore[attr-defined]
        for iid in list(tree.selection()):
            if tree.exists(iid):
                tree.delete(iid)
        self._sync_audit_selection_and_count(first_idx)

    def _run_audit_disk_batch(
        self, task_label: str, done_msg: str, work_fn: Callable[[], None]
    ) -> None:
        """Exécute la persistance audit sur disque sans bloquer l'interface."""
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            work_fn()
            self.status_var.set(done_msg)
            return

        def _bg_worker() -> None:
            """Écrit les décisions sur disque en arrière-plan."""
            try:
                work_fn()
            finally:
                if not getattr(self, "_closing", False) and hasattr(self, "after"):
                    try:
                        self.after(0, _finish_bg)  # type: ignore[attr-defined]
                    except (RuntimeError, tk.TclError):
                        pass

        def _finish_bg() -> None:
            """Met à jour la barre de statut à la fin de l'écriture disque."""
            bg_fn = getattr(self, "_set_background_task", None)
            if callable(bg_fn):
                bg_fn("audit_decision", "")
            self.status_var.set(done_msg)

        self.status_var.set(task_label)
        bg_fn = getattr(self, "_set_background_task", None)
        if callable(bg_fn):
            bg_fn("audit_decision", task_label)
        threading.Thread(target=_bg_worker, daemon=True).start()

    def _approve_selected_audit(self) -> None:
        """Valide le remplacement en lot pour les lignes sélectionnées."""
        pairs = self._get_selected_audit_pairs()
        if not pairs:
            return
        ini_path: str = self.current_ini_var.get()
        edit_var = self.audit_alias_edit_var  # type: ignore[attr-defined]
        custom_alias: str = edit_var.get().strip() if len(pairs) == 1 else ""
        first_idx: int = min(idx for _, _, idx in pairs)
        self._remove_selected_audit_rows_immediately(first_idx)

        def _persist() -> None:
            """Enregistre les règles de masquage et purge le rapport d'audit."""
            for cand_txt, default_alias, _ in pairs:
                self.controller.approve_audit_mask(
                    ini_path, cand_txt, custom_alias or default_alias
                )

        self._run_audit_disk_batch(
            "Enregistrement des remplacements...",
            f"{len(pairs)} remplacement(s) validé(s).",
            _persist,
        )

    def _exclude_selected_audit(self) -> None:
        """Ignore en lot tous les faux positifs sélectionnés dans le tableau."""
        pairs = self._get_selected_audit_pairs()
        if not pairs:
            return
        ini_path: str = self.current_ini_var.get()
        first_idx: int = min(idx for _, _, idx in pairs)
        self._remove_selected_audit_rows_immediately(first_idx)

        def _persist() -> None:
            """Ajoute les faux positifs aux exclusions et purge le rapport."""
            for cand_txt, _, _ in pairs:
                self.controller.exclude_audit_false_positive(ini_path, cand_txt)

        self._run_audit_disk_batch(
            "Enregistrement des faux positifs...",
            f"{len(pairs)} faux positif(s) ignoré(s).",
            _persist,
        )

    def _apply_audit_and_go_export(self) -> None:
        """Relance l'anonymisation depuis les textes extraits puis ouvre l'export."""
        start_fn = self._start_job  # type: ignore[attr-defined]
        start_fn("reset_anonymize_only", go_export_after=True)
