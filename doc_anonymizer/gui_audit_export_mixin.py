# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_audit_export_mixin.py."""

import json
import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_dialogs import BeforeAfterPreviewDialog
from doc_anonymizer.text_utils import DocumentTextUtils


class GuiAuditExportMixin(GuiDeanonActionsMixin):
    """Mixin gérant l'audit résiduel, les requêtes IA et le Pack Avocat."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str

    def _update_export_mode_visibility(self) -> None:
        """Affiche le panneau d'export correspondant au mode actif."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        self.frame_export_ia.pack_forget()  # type: ignore[attr-defined]
        self.frame_export_lawyer.pack_forget()  # type: ignore[attr-defined]
        target = (
            self.frame_export_lawyer  # type: ignore[attr-defined]
            if self.workflow_mode == "lawyer"
            else self.frame_export_ia  # type: ignore[attr-defined]
        )
        target.pack(fill="both", expand=True)

    def _on_prompt_selected(self, _event: object = None) -> None:
        """Met à jour l'aperçu du modèle de requête IA sélectionné."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        choice: str = self.prompt_choice_var.get()  # type: ignore[attr-defined]
        templates = self.controller.AI_PROMPT_TEMPLATES
        idx: int = next((i for i, (lbl, _) in enumerate(templates) if lbl == choice), 0)
        if 0 <= idx < len(templates):
            _, body = templates[idx]
            self.txt_prompt_preview.delete("1.0", "end")  # type: ignore[attr-defined]
            self.txt_prompt_preview.insert("1.0", body)  # type: ignore[attr-defined]

    def _copy_selected_prompt(self) -> None:
        """Copie la requête IA affichée dans le presse-papiers."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        txt: str = self.txt_prompt_preview.get("1.0", "end-1c").strip()  # type: ignore[attr-defined]
        if txt:
            self.clipboard_clear()  # type: ignore[attr-defined]
            self.clipboard_append(txt)  # type: ignore[attr-defined]
            self.status_var.set("Requête IA copiée dans le presse-papiers !")
            messagebox.showinfo("Copié", "La requête IA a été copiée.")

    def _redact_workspace_pdfs_ui(self) -> None:
        """Exécute le caviardage visuel irréversible des PDF du dossier actif."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        nb_pdfs, nb_zones, out_dir = self.controller.redact_workspace_pdfs(ini_path)
        if nb_pdfs == 0:
            messagebox.showinfo(
                "Aucun PDF", "Aucun fichier PDF trouvé dans ce dossier."
            )
            return
        self.status_var.set(
            f"{nb_pdfs} PDF caviardé(s) ({nb_zones} zone(s) masquée(s))."
        )
        messagebox.showinfo(
            "Caviardage PDF terminé",
            f"{nb_pdfs} PDF caviardé(s) ({nb_zones} zone(s) masquée(s)) :\n{out_dir}",
        )
        self._open_path_in_os(out_dir)  # type: ignore[attr-defined]

    def _load_audit_counts_map(self, ini_path: str) -> Dict[str, int]:
        """Charge les compteurs d'occurrences depuis .anonymization_state.json."""
        paths = self.controller.resolve_workspace_paths(ini_path)
        state_file: str = os.path.join(
            paths["results_dir"], ".anonymization_state.json"
        )
        if not os.path.isfile(state_file):
            return {}
        try:
            with open(state_file, "r", encoding="utf-8") as f_st:
                payload = json.load(f_st)
            raw_counts = (
                payload.get("compteur_paires", {}) if isinstance(payload, dict) else {}
            )
            if isinstance(raw_counts, dict):
                normalized_map: Dict[str, int] = {}
                for k, v in raw_counts.items():
                    norm_k: str = DocumentTextUtils.normalize_word(str(k))
                    if norm_k:
                        normalized_map[norm_k] = normalized_map.get(norm_k, 0) + int(v)
                return normalized_map
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        return {}

    def _refresh_audit_list(self, keep_index: int = 0) -> None:
        """Actualise le tableau des noms propres résiduels avec occurrences."""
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
        has_trans: bool = bool(
            AuditReviewService._iter_transcription_files(
                paths.get("transcriptions_dir", "")
            )
        )
        candidates = self.controller.load_audit_candidates(ini_path)
        counts_map: Dict[str, int] = self._load_audit_counts_map(ini_path)
        for cand, alias in candidates:
            if has_trans:
                occ: int = AuditReviewService.count_candidate_occurrences(paths, cand)
                occ_lbl: str = f"{occ}x" if occ > 0 else "0x (obsolète)"
            else:
                occ = counts_map.get(DocumentTextUtils.normalize_word(cand), 1)
                occ_lbl = f"{occ}x"
            tree.insert("", "end", values=(occ_lbl, cand, alias))
        self.audit_count_var.set(  # type: ignore[attr-defined]
            (
                f"{len(candidates)} élément(s) à vérifier (Entrée = Aperçu, M ="
                " Masquer, I = Ignorer)."  # fmt: skip
            )
        )
        children = tree.get_children()
        if children:
            next_iid = children[min(max(0, keep_index), len(children) - 1)]
            tree.selection_set(next_iid)
            tree.focus(next_iid)
            self._on_audit_row_selected()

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
            _, alias_txt, _ = next(iter(pairs))
            self.audit_alias_edit_var.set(alias_txt)  # type: ignore[attr-defined]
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
        alias_txt: str = self.audit_alias_edit_var.get().strip() or default_alias  # type: ignore[attr-defined]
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

    def _approve_selected_audit(self) -> None:
        """Masque en lot tous les candidats sélectionnés dans le tableau d'audit."""
        pairs = self._get_selected_audit_pairs()
        if not pairs:
            return
        ini_path: str = self.current_ini_var.get()
        custom_alias: str = (
            self.audit_alias_edit_var.get().strip() if len(pairs) == 1 else ""
        )  # type: ignore[attr-defined]
        first_idx: int = min(idx for _, _, idx in pairs)
        for cand_txt, default_alias, _ in pairs:
            self.controller.approve_audit_mask(
                ini_path, cand_txt, custom_alias or default_alias
            )
        self._refresh_audit_list(keep_index=first_idx)
        self.status_var.set(f"{len(pairs)} règle(s) de masquage ajoutée(s).")

    def _exclude_selected_audit(self) -> None:
        """Ignore en lot tous les faux positifs sélectionnés dans le tableau d'audit."""
        pairs = self._get_selected_audit_pairs()
        if not pairs:
            return
        ini_path: str = self.current_ini_var.get()
        first_idx: int = min(idx for _, _, idx in pairs)
        for cand_txt, _, _ in pairs:
            self.controller.exclude_audit_false_positive(ini_path, cand_txt)
        self._refresh_audit_list(keep_index=first_idx)
        self.status_var.set(f"{len(pairs)} faux positif(s) ignoré(s).")

    def _apply_audit_and_go_export(self) -> None:
        """Relance l'anonymisation avec les règles validées puis ouvre l'export."""
        self._start_job("anonymize_only", go_export_after=True)  # type: ignore[attr-defined]

    def _finish_lawyer_pack_export(
        self, count: int, out_folder: str, err_msg: str = ""
    ) -> None:
        """Finalise l'export du Pack Avocat sur le thread graphique."""
        self._lawyer_pack_running = False
        if hasattr(self, "_set_background_task"):
            self._set_background_task("lawyer_pack", "")  # type: ignore[attr-defined]
        if err_msg:
            self.status_var.set("Échec de la génération du Pack Avocat.")
            messagebox.showerror("Erreur Pack Avocat", err_msg)
            return
        if count == 0:
            self.status_var.set("Aucune pièce extraite pour le Pack Avocat.")
            messagebox.showinfo("Aucune pièce extraite", "Lancez d'abord l'étape 5.")
            return
        self.status_var.set(f"Pack Avocat prêt : {count} pièce(s) numérotée(s).")
        messagebox.showinfo(
            "Pack Avocat Nominatif prêt",
            f"{count} pièce(s) numérotée(s) !\n{out_folder}",
        )
        self._open_path_in_os(out_folder)  # type: ignore[attr-defined]

    def _export_lawyer_pack(self) -> None:
        """Génère le Pack Avocat Nominatif en arrière-plan."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or getattr(self, "_lawyer_pack_running", False):
            return
        paths = self.controller.resolve_workspace_paths(ini_path)
        cfg = PipelineConfig(ini_path)
        selected_set: Optional[Set[str]] = None
        if self.lawyer_filter_mode_var.get() == "ai_list":  # type: ignore[attr-defined]
            raw_list: str = self.txt_ai_pieces_list.get("1.0", "end-1c").strip()  # type: ignore[attr-defined]
            selected_set = self.controller.resolve_ai_selected_extracted_files(
                ini_path, raw_list
            )
            if not selected_set:
                messagebox.showwarning(
                    "Aucune pièce reconnue", "Aucun chemin valide trouvé."
                )
                return
        out_dir: str = os.path.join(
            os.path.dirname(os.path.abspath(ini_path)), "pack_avocat"
        )
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)

        def _work() -> Tuple[int, str]:
            """Construit le recueil Word, le bordereau CSV et copie les médias."""
            from doc_anonymizer.dossier_exporter import LawyerDossierExporter

            exporter = LawyerDossierExporter(
                results_dir=paths["results_dir"],
                export_dir=out_dir,
                transcriptions_dir=paths["transcriptions_dir"],
                sources_dir=paths["sources_dir"],
                mapping_file=paths["mapping_file"],
                selected_extracted_files=selected_set,
                date_filter=cfg.date_filter,
                clean_metadata=cfg.clean_metadata_before_export,
            )
            return exporter.export_lawyer_pack()

        if is_sync:
            cnt, folder = _work()
            self._finish_lawyer_pack_export(cnt, folder)
            return
        self._lawyer_pack_running = True
        self.status_var.set("Génération du Pack Avocat Nominatif en cours...")
        if hasattr(self, "_set_background_task"):
            self._set_background_task("lawyer_pack", "Génération du Pack Avocat...")  # type: ignore[attr-defined]
        threading.Thread(
            target=lambda: self._run_lawyer_pack_bg(_work), daemon=True
        ).start()

    def _run_lawyer_pack_bg(self, work_fn: Any) -> None:
        """Exécute la construction du Pack Avocat hors du thread principal."""
        try:
            cnt, folder = work_fn()
            err = ""
        except Exception as exc:
            cnt, folder, err = 0, "", str(exc)
        if not getattr(self, "_closing", False) and hasattr(self, "after"):
            try:
                self.after(0, lambda: self._finish_lawyer_pack_export(cnt, folder, err))  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass
