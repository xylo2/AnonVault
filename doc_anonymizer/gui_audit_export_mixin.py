# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant l'audit résiduel (Étape 7) et le relais vers les exports."""

import sys
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.gui_audit_actions_helper import apply_audit_state_batch
from doc_anonymizer.gui_audit_loader import (
    build_initial_audit_items,
    compute_exact_audit_items,
    load_audit_counts_map,
    start_audit_bg_recount,
)
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_dialogs import BeforeAfterPreviewDialog
from doc_anonymizer.gui_lawyer_pack_mixin import GuiLawyerPackMixin

_AUDIT_STATE_LABELS: Dict[str, str] = {
    "pending": "À vérifier",
    "masked": "✓ Masqué",
    "ignored": "✕ Ignoré",
}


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

    def _apply_exact_audit_counts(self, exact_items: List[Dict[str, str]]) -> None:
        """Met à jour la colonne OCC. des entrées chargées."""
        occ_by_cand: Dict[str, str] = {
            str(it.get("candidate", "")).strip().lower(): str(it.get("occ_lbl", ""))
            for it in exact_items
        }
        items: List[Dict[str, str]] = getattr(self, "_audit_items", [])
        for it in items:
            new_occ = occ_by_cand.get(str(it.get("candidate", "")).strip().lower())
            if new_occ:
                it["occ_lbl"] = new_occ
        self._render_audit_tree()

    def _update_audit_filter_tabs_counts(self) -> None:
        """Met à jour les compteurs sur les 4 onglets segmentés de l'Étape 7."""
        items: List[Dict[str, str]] = getattr(self, "_audit_items", [])
        n_pend: int = sum(1 for it in items if it.get("state") == "pending")
        n_mask: int = sum(1 for it in items if it.get("state") == "masked")
        n_ign: int = sum(1 for it in items if it.get("state") == "ignored")
        tabs = getattr(self, "tabs_audit_view", None)
        if tabs is not None and hasattr(tabs, "set_option_labels"):
            tabs.set_option_labels(
                {
                    "pending": f"À vérifier ({n_pend})",
                    "masked": f"Masqués ({n_mask})",
                    "ignored": f"Ignorés ({n_ign})",
                    "all": f"Tous ({len(items)})",
                }
            )
        if hasattr(self, "audit_count_var"):
            self.audit_count_var.set(  # type: ignore[attr-defined]
                f"{n_pend} à vérifier • {n_mask} masqué(s) • {n_ign} ignoré(s)"
            )

    def _render_audit_tree(self, keep_index: int = 0) -> None:
        """Affiche les entrées d'audit filtrées par l'onglet actif."""
        tree = getattr(self, "audit_tree", None)
        if tree is None:
            return
        for iid in tree.get_children():
            tree.delete(iid)
        items: List[Dict[str, str]] = getattr(self, "_audit_items", [])
        view_var = getattr(self, "audit_filter_view_var", None)
        active_view: str = view_var.get() if view_var is not None else "pending"
        for idx, it in enumerate(items):
            st: str = str(it.get("state", "pending"))
            if active_view != "all" and st != active_view:
                continue
            tags = (st,) if st in ("masked", "ignored") else ()
            tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    it.get("occ_lbl", "1x"),
                    _AUDIT_STATE_LABELS.get(st, "À vérifier"),
                    it.get("candidate", ""),
                    it.get("alias", ""),
                ),
                tags=tags,
            )
        self._update_audit_filter_tabs_counts()
        self._sync_audit_selection_and_count(keep_index)

    def _on_audit_view_changed(self) -> None:
        """Rafraîchit le tableau lors du changement d'onglet de statut."""
        self._render_audit_tree(keep_index=0)

    def _refresh_audit_list(self, keep_index: int = 0) -> None:
        """Actualise le tableau des noms propres résiduels sans bloquer l'UI."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("audit")  # type: ignore[attr-defined]
        self._audit_dirty_pending_reanon: bool = False
        view_var = getattr(self, "audit_filter_view_var", None)
        if view_var is not None:
            view_var.set("pending")
        self.audit_alias_edit_var.set("")  # type: ignore[attr-defined]
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            self._audit_items = []
            self._render_audit_tree(keep_index)
            return
        paths = self.controller.resolve_workspace_paths(ini_path)
        candidates = self.controller.load_audit_candidates(ini_path)
        counts_map: Dict[str, int] = load_audit_counts_map(paths)
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._audit_items = compute_exact_audit_items(paths, candidates, counts_map)
        else:
            self._audit_items = build_initial_audit_items(paths, candidates, counts_map)
        self._render_audit_tree(keep_index)
        if hasattr(self, "status_var"):
            self.status_var.set(
                f"Contrôle qualité : {len(self._audit_items)} candidat(s) chargé(s)."
            )
        if not is_sync and candidates:
            start_audit_bg_recount(self, ini_path, paths, candidates, counts_map)

    def _sync_audit_selection_and_count(self, keep_index: int = 0) -> None:
        """Sélectionne la ligne suivante dans la vue filtrée."""
        tree = self.audit_tree  # type: ignore[attr-defined]
        children = tree.get_children()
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
        """Retourne toutes les paires (candidat, alias, index_item) sélectionnées."""
        tree = self.audit_tree  # type: ignore[attr-defined]
        items: List[Dict[str, str]] = getattr(self, "_audit_items", [])
        pairs: List[Tuple[str, str, int]] = []
        for iid in tree.selection():
            if str(iid).isdigit() and 0 <= int(iid) < len(items):
                idx: int = int(iid)
                it = items[idx]
                pairs.append(
                    (
                        str(it.get("candidate", "")).strip(),
                        str(it.get("alias", "")).strip(),
                        idx,
                    )
                )
        return pairs

    def _get_selected_audit_pair(self) -> Optional[Tuple[str, str, int]]:
        """Retourne la première paire sélectionnée dans le tableau d'audit."""
        return next(iter(self._get_selected_audit_pairs()), None)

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
        paths = self.controller.resolve_workspace_paths(self.current_ini_var.get())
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

    def _approve_selected_audit(self) -> None:
        """Valide le remplacement en lot pour les lignes sélectionnées."""
        ini_path: str = self.current_ini_var.get()
        edit_var = self.audit_alias_edit_var  # type: ignore[attr-defined]
        custom_alias: str = edit_var.get().strip()
        self._audit_dirty_pending_reanon = True

        def _persist(pairs: List[Tuple[str, str, int]]) -> None:
            """Enregistre les règles de masquage sans purger le tableau."""
            for cand_txt, default_alias, _ in pairs:
                chosen: str = custom_alias if len(pairs) == 1 else ""
                self.controller.approve_audit_mask(
                    ini_path, cand_txt, chosen or default_alias
                )

        apply_audit_state_batch(
            self,
            "masked",
            "Enregistrement des remplacements...",
            "Remplacement(s) validé(s).",
            _persist,
        )

    def _exclude_selected_audit(self) -> None:
        """Ignore en lot tous les faux positifs sélectionnés dans le tableau."""
        ini_path: str = self.current_ini_var.get()
        self._audit_dirty_pending_reanon = True

        def _persist(pairs: List[Tuple[str, str, int]]) -> None:
            """Ajoute les faux positifs aux exclusions."""
            for cand_txt, _, _ in pairs:
                self.controller.exclude_audit_false_positive(ini_path, cand_txt)

        apply_audit_state_batch(
            self,
            "ignored",
            "Enregistrement des faux positifs...",
            "Faux positif(s) ignoré(s).",
            _persist,
        )

    def _reset_selected_audit(self) -> None:
        """Remet en lot les lignes sélectionnées en statut 'À vérifier'."""
        ini_path: str = self.current_ini_var.get()
        self._audit_dirty_pending_reanon = True

        def _persist(pairs: List[Tuple[str, str, int]]) -> None:
            """Retire les règles associées pour remettre à vérifier."""
            for cand_txt, _, _ in pairs:
                self.controller.reset_audit_decision(ini_path, cand_txt)

        apply_audit_state_batch(
            self,
            "pending",
            "Réinitialisation des décisions...",
            "Élément(s) remis à vérifier.",
            _persist,
        )

    def _apply_audit_and_go_export(self) -> None:
        """Relance l'anonymisation depuis les textes extraits puis ouvre l'export."""
        self._audit_dirty_pending_reanon = False
        start_fn = self._start_job  # type: ignore[attr-defined]
        start_fn("reset_anonymize_only", go_export_after=True)

    def _go_next_from_audit_direct(self) -> None:
        """Passe directement aux lots avec alerte si des choix restent à appliquer."""
        if getattr(self, "_audit_dirty_pending_reanon", False):
            proceed: bool = messagebox.askyesno(
                "Décisions non appliquées aux lots",
                "Vous avez modifié des règles de masquage sans cliquer sur "
                "« Ré-anonymiser les lots ».\n\n"
                "Si vous continuez maintenant, les lots IA existants ne tiendront "
                "pas encore compte de vos derniers changements.\n\n"
                "Continuer malgré tout vers l'étape suivante ?",
            )
            if not proceed:
                return
        self._show_page("export")  # type: ignore[attr-defined]
