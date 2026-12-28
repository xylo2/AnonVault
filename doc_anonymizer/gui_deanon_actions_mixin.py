# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Actions de désanonymisation et génération de requête IA de suivi (Étape 9)."""

import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List
from doc_anonymizer.gui_deanon_table_helpers import (
    render_deanon_treeview,
    sync_deanon_row_selection,
)
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")
from text_anonymizer import AiFollowupPromptBuilder  # noqa: E402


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
        files_list: List[str] = self.deanon_files  # type: ignore[attr-defined]
        for p in self.controller.list_archived_ai_files(ini_path):
            if p not in files_list:
                files_list.append(p)
        if files_list and not self.deanon_proposals:  # type: ignore[attr-defined]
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
        files_list: List[str] = self.deanon_files  # type: ignore[attr-defined]
        for p in picked:
            norm_p: str = os.path.normpath(p)
            if norm_p not in files_list:
                files_list.append(norm_p)
        self._run_deanon_analysis()

    def _clear_deanon_files(self) -> None:
        """Vide la liste des fichiers IA sélectionnés."""
        self.deanon_files = []  # type: ignore[attr-defined]
        self.deanon_proposals = []  # type: ignore[attr-defined]
        f_var = self.deanon_files_var  # type: ignore[attr-defined]
        f_var.set("Aucun document IA sélectionné pour le moment.")
        edit_var = self.deanon_edit_val_var  # type: ignore[attr-defined]
        edit_var.set("")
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
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            bg_fn("deanon_scan", "")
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
        names_preview: str = ", ".join(os.path.basename(p) for p in archived_paths[:4])
        extra: str = f" (+{len(archived_paths) - 4})" if len(archived_paths) > 4 else ""
        f_var = self.deanon_files_var  # type: ignore[attr-defined]
        f_var.set(
            f"{len(archived_paths)} fichier(s) archivé(s) : {names_preview}{extra}"
        )
        self._render_deanon_tree()
        self.status_var.set(f"Analyse terminée : {len(proposals)} terme(s) détecté(s).")

    def _run_deanon_analysis(self) -> None:
        """Analyse les fichiers IA en arrière-plan et remplit le tableau."""
        ini_path: str = self.current_ini_var.get()
        files_list: List[str] = getattr(self, "deanon_files", [])
        if not ini_path or not files_list or getattr(self, "_deanon_analyzing", False):
            return
        files_snap: List[str] = list(files_list)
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
        bg_fn = getattr(self, "_set_background_task", None)
        if bg_fn is not None:
            bg_fn("deanon_scan", "Analyse des documents IA...")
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
        tree = getattr(self, "deanon_tree", None)
        if tree is not None:
            props: List[Dict[str, Any]] = getattr(self, "deanon_proposals", [])
            render_deanon_treeview(tree, props)

    def _on_deanon_row_selected(self, _event: object = None) -> None:
        """Met à jour les choix probables de la ligne sélectionnée."""
        tree = self.deanon_tree  # type: ignore[attr-defined]
        props: List[Dict[str, Any]] = getattr(self, "deanon_proposals", [])
        edit_var = self.deanon_edit_val_var  # type: ignore[attr-defined]
        alt_var = self.deanon_alt_var  # type: ignore[attr-defined]
        combo = getattr(self, "combo_deanon_alts", None)
        sync_deanon_row_selection(tree, props, edit_var, alt_var, combo)

    def _on_deanon_alt_picked(self) -> None:
        """Applique le choix probable sélectionné dans le menu déroulant."""
        alt_var = self.deanon_alt_var  # type: ignore[attr-defined]
        picked: str = alt_var.get().strip()
        if picked and not picked.startswith(("Choix probables", "Aucun choix")):
            edit_var = self.deanon_edit_val_var  # type: ignore[attr-defined]
            edit_var.set(picked)
            self._apply_deanon_row_edit()

    def _apply_deanon_row_edit(self) -> None:
        """Applique la modification saisie sur la ligne sélectionnée."""
        tree = self.deanon_tree  # type: ignore[attr-defined]
        sel = tree.selection()
        if not sel:
            messagebox.showinfo("Sélection requise", "Sélectionnez d'abord une ligne.")
            return
        idx: int = int(next(iter(sel)))
        edit_var = self.deanon_edit_val_var  # type: ignore[attr-defined]
        new_val: str = edit_var.get().strip()
        props: List[Dict[str, Any]] = getattr(self, "deanon_proposals", [])
        if 0 <= idx < len(props):
            props[idx]["proposed"] = new_val
            props[idx]["apply"] = bool(new_val)
            if new_val:
                props[idx]["status"] = "Validé manuellement"
            self._render_deanon_tree()
            tree.selection_set(str(idx))

    def _toggle_deanon_row_apply(self) -> None:
        """Active ou désactive en lot toutes les lignes sélectionnées."""
        tree = self.deanon_tree  # type: ignore[attr-defined]
        props: List[Dict[str, Any]] = getattr(self, "deanon_proposals", [])
        valid: List[int] = [
            int(s)
            for s in tree.selection()
            if str(s).isdigit() and 0 <= int(s) < len(props)
        ]
        for idx in valid:
            props[idx]["apply"] = not bool(props[idx].get("apply"))
        if valid:
            self._render_deanon_tree()
            tree.selection_set([str(i) for i in valid])

    def _export_deanonymized_files(self) -> None:
        """Génère les documents restitués suffixés '_nominatif'."""
        ini_path: str = self.current_ini_var.get()
        files_list: List[str] = getattr(self, "deanon_files", [])
        if not ini_path or not files_list:
            messagebox.showwarning("Aucun fichier", "Ajoutez d'abord un document IA.")
            return
        try:
            props: List[Dict[str, Any]] = getattr(self, "deanon_proposals", [])
            exported, out_dir = self.controller.export_deanonymized_ai_files(
                ini_path, files_list, props
            )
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
            self,  # type: ignore[arg-type]
            raw_ai_text=raw_ai,
            recent_batches=batches,
            on_anonymize_notes=_anon_notes,
        )
