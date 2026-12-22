# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions de désanonymisation et génération de requête IA de suivi (Étape 9)."""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List


class GuiDeanonActionsMixin:
    """Gère l'analyse, la modification, l'export _nominatif et la relance IA."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _sync_archived_deanon_files(self) -> None:
        """Charge les fichiers IA déjà archivés dans retour_ia_brut/."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        archived: List[str] = self.controller.list_archived_ai_files(ini_path)
        for p in archived:
            if p not in self.deanon_files:  # type: ignore[attr-defined]
                self.deanon_files.append(p)  # type: ignore[attr-defined]
        if self.deanon_files and not self.deanon_proposals:  # type: ignore[attr-defined]
            self._run_deanon_analysis()

    def _select_deanon_files(self) -> None:
        """Ouvre le sélecteur de documents retournés par l'IA."""
        if not self.current_ini_var.get():
            messagebox.showwarning(
                "Dossier requis", "Ouvrez d'abord un dossier à l'étape 0."
            )
            return
        picked = filedialog.askopenfilenames(
            title="Sélectionner les documents retournés par l'IA",
            filetypes=[
                (
                    "Documents pris en charge",
                    "*.txt *.md *.doc *.docx *.odt *.rtf *.html *.csv",
                ),
                ("Tous les fichiers", "*.*"),
            ],
        )
        if not picked:
            return
        for p in picked:
            norm_p: str = os.path.normpath(p)
            if norm_p not in self.deanon_files:  # type: ignore[attr-defined]
                self.deanon_files.append(norm_p)  # type: ignore[attr-defined]
        self._run_deanon_analysis()

    def _clear_deanon_files(self) -> None:
        """Vide la liste des fichiers IA sélectionnés."""
        self.deanon_files = []  # type: ignore[attr-defined]
        self.deanon_proposals = []  # type: ignore[attr-defined]
        self.deanon_files_var.set("Aucun document IA sélectionné pour le moment.")  # type: ignore[attr-defined]
        self.deanon_edit_val_var.set("")  # type: ignore[attr-defined]
        self._render_deanon_tree()

    def _apply_deanon_analysis_result(
        self,
        ini_path: str,
        proposals: List[Dict[str, Any]],
        archived_paths: List[str],
        err_msg: str = "",
    ) -> None:
        """Applique les propositions de désanonymisation sur le thread UI."""
        self._deanon_analyzing = False
        if hasattr(self, "_set_background_task"):
            self._set_background_task("deanon_scan", "")  # type: ignore[attr-defined]
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        if err_msg:
            self.status_var.set("Échec de l'analyse des documents IA.")
            messagebox.showerror(
                "Erreur d'analyse", f"Impossible d'analyser les fichiers :\n{err_msg}"
            )
            return
        self.deanon_files = archived_paths  # type: ignore[attr-defined]
        self.deanon_proposals = proposals  # type: ignore[attr-defined]
        names_preview: str = ", ".join(
            os.path.basename(p) for p in self.deanon_files[:4]
        )  # type: ignore[attr-defined]
        extra: str = (
            f" (+{len(self.deanon_files) - 4})" if len(self.deanon_files) > 4 else ""
        )  # type: ignore[attr-defined]
        self.deanon_files_var.set(  # type: ignore[attr-defined]
            (
                f"{len(self.deanon_files)} fichier(s) archivé(s) :"
                f" {names_preview}{extra}"  # type: ignore[attr-defined]  # fmt: skip
            )
        )
        self._render_deanon_tree()
        self.status_var.set(f"Analyse terminée : {len(proposals)} terme(s) détecté(s).")

    def _run_deanon_analysis(self) -> None:
        """Analyse les fichiers IA en arrière-plan et remplit le tableau."""
        ini_path: str = self.current_ini_var.get()
        if (
            not ini_path
            or not self.deanon_files
            or getattr(self, "_deanon_analyzing", False)
        ):  # type: ignore[attr-defined]
            return
        files_snap: List[str] = list(self.deanon_files)  # type: ignore[attr-defined]
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            try:
                props, _, arch = self.controller.analyze_ai_files_for_deanonymization(
                    ini_path, files_snap
                )
                self._apply_deanon_analysis_result(ini_path, props, arch)
            except Exception as exc:
                self._apply_deanon_analysis_result(ini_path, [], files_snap, str(exc))
            return
        self._deanon_analyzing = True
        self.status_var.set("Analyse des documents IA en cours...")
        if hasattr(self, "_set_background_task"):
            self._set_background_task("deanon_scan", "Analyse des documents IA...")  # type: ignore[attr-defined]
        threading.Thread(
            target=lambda: self._run_deanon_bg_worker(ini_path, files_snap), daemon=True
        ).start()

    def _run_deanon_bg_worker(self, ini_path: str, files_snap: List[str]) -> None:
        """Exécute l'analyse de désanonymisation hors du thread graphique."""
        try:
            props, _, arch = self.controller.analyze_ai_files_for_deanonymization(
                ini_path, files_snap
            )
            err = ""
        except Exception as exc:
            props, arch, err = [], files_snap, str(exc)
        if not getattr(self, "_closing", False) and hasattr(self, "after"):
            try:
                self.after(
                    0,
                    lambda: self._apply_deanon_analysis_result(
                        ini_path, props, arch, err
                    ),
                )  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

    def _render_deanon_tree(self) -> None:
        """Affiche les propositions de désanonymisation dans le tableau."""
        if not hasattr(self, "deanon_tree"):
            return
        tree = self.deanon_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        for idx, item in enumerate(self.deanon_proposals):  # type: ignore[attr-defined]
            is_on: bool = bool(item.get("apply")) and bool(
                str(item.get("proposed") or "").strip()
            )
            tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    "✓ Oui" if is_on else "✕ Non",
                    item.get("token", ""),
                    item.get("proposed", ""),
                    item.get("status", ""),
                    item.get("count", 1),
                    item.get("context", ""),
                ),
                tags=("kept" if is_on else "ignored",),
            )

    def _on_deanon_row_selected(self, _event: object = None) -> None:
        """Met à jour les choix probables de la ligne sélectionnée."""
        sel = self.deanon_tree.selection()  # type: ignore[attr-defined]
        if not sel:
            return
        idx_s: str = next(iter(sel))
        if idx_s.isdigit() and 0 <= int(idx_s) < len(self.deanon_proposals):  # type: ignore[attr-defined]
            item = self.deanon_proposals[int(idx_s)]  # type: ignore[attr-defined]
            self.deanon_edit_val_var.set(str(item.get("proposed") or ""))  # type: ignore[attr-defined]
            alts: List[str] = [
                str(a) for a in item.get("alternatives", []) if str(a).strip()
            ]
            if hasattr(self, "combo_deanon_alts"):
                hdr: str = (
                    f"Choix probables ({len(alts)})..."
                    if alts
                    else "Aucun choix probable"
                )
                self.combo_deanon_alts.configure(values=[hdr] + alts if alts else [hdr])  # type: ignore[attr-defined]
                self.deanon_alt_var.set(hdr)  # type: ignore[attr-defined]

    def _on_deanon_alt_picked(self) -> None:
        """Applique le choix probable sélectionné dans le menu déroulant."""
        picked: str = self.deanon_alt_var.get().strip()  # type: ignore[attr-defined]
        if picked and not picked.startswith(("Choix probables", "Aucun choix")):
            self.deanon_edit_val_var.set(picked)  # type: ignore[attr-defined]
            self._apply_deanon_row_edit()

    def _apply_deanon_row_edit(self) -> None:
        """Applique la modification saisie sur la ligne sélectionnée."""
        sel = self.deanon_tree.selection()  # type: ignore[attr-defined]
        if not sel:
            messagebox.showinfo("Sélection requise", "Sélectionnez d'abord une ligne.")
            return
        idx: int = int(next(iter(sel)))
        new_val: str = self.deanon_edit_val_var.get().strip()  # type: ignore[attr-defined]
        if 0 <= idx < len(self.deanon_proposals):  # type: ignore[attr-defined]
            self.deanon_proposals[idx]["proposed"] = new_val  # type: ignore[attr-defined]
            self.deanon_proposals[idx]["apply"] = bool(new_val)  # type: ignore[attr-defined]
            if new_val:
                self.deanon_proposals[idx]["status"] = "Validé manuellement"  # type: ignore[attr-defined]
            self._render_deanon_tree()
            self.deanon_tree.selection_set(str(idx))  # type: ignore[attr-defined]

    def _toggle_deanon_row_apply(self) -> None:
        """Active ou désactive en lot toutes les lignes sélectionnées."""
        sel = self.deanon_tree.selection()  # type: ignore[attr-defined]
        valid: List[int] = [
            int(s)
            for s in sel
            if str(s).isdigit() and 0 <= int(s) < len(self.deanon_proposals)
        ]  # type: ignore[attr-defined]
        for idx in valid:
            self.deanon_proposals[idx]["apply"] = not bool(
                self.deanon_proposals[idx].get("apply")
            )  # type: ignore[attr-defined]
        if valid:
            self._render_deanon_tree()
            self.deanon_tree.selection_set([str(i) for i in valid])  # type: ignore[attr-defined]

    def _export_deanonymized_files(self) -> None:
        """Génère les documents restitués suffixés '_nominatif'."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not self.deanon_files:  # type: ignore[attr-defined]
            messagebox.showwarning("Aucun fichier", "Ajoutez d'abord un document IA.")
            return
        try:
            exported, out_dir = self.controller.export_deanonymized_ai_files(
                ini_path, self.deanon_files, self.deanon_proposals
            )  # type: ignore[attr-defined]
        except Exception as exc:
            messagebox.showerror(
                "Erreur d'export", f"Impossible de générer les documents :\n{exc}"
            )
            return
        messagebox.showinfo(
            "Documents nominatifs générés",
            f"{len(exported)} fichier(s) créé(s) dans :\n{out_dir}",
        )
        self._open_path_in_os(out_dir)  # type: ignore[attr-defined]

    def _open_ai_followup_dialog(self) -> None:
        """Ouvre l'assistant de requête IA de suivi à l'étape 9."""
        from doc_anonymizer.ai_followup_prompt import AiFollowupPromptBuilder
        from doc_anonymizer.deanonymizer import DocumentDeanonymizer
        from doc_anonymizer.gui_ai_followup_dialog import AiFollowupPromptDialog

        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            messagebox.showwarning(
                "Dossier requis", "Ouvrez d'abord un dossier à l'étape 0."
            )
            return
        paths: Dict[str, str] = self.controller.resolve_workspace_paths(ini_path)
        raw_ai: str = "\n\n".join(
            DocumentDeanonymizer.read_document_text(fp)
            for fp in getattr(self, "deanon_files", [])
            if os.path.isfile(fp)
        )
        batches: List[str] = AiFollowupPromptBuilder.list_recent_batch_files(
            paths.get("results_dir", "")
        )

        def _anon_notes(notes_txt: str) -> str:
            """Anonymise les précisions complémentaires saisies par l'utilisateur."""
            from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
            from doc_anonymizer.config_manager import PipelineConfig

            runner = DocumentAnonymizationRunner(PipelineConfig(ini_path))
            return (
                runner.anonymize_text(notes_txt) if runner.initialize() else notes_txt
            )

        AiFollowupPromptDialog(
            self,
            raw_ai_text=raw_ai,
            recent_batches=batches,
            on_anonymize_notes=_anon_notes,
        )  # type: ignore[arg-type]
