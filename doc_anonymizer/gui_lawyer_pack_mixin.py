# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant les requêtes IA, le caviardage PDF et le Pack Avocat."""

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Optional, Set, Tuple
from doc_anonymizer.config_manager import PipelineConfig


class GuiLawyerPackMixin:
    """Actions d'export IA, de caviardage PDF et du Pack Avocat."""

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
        summary: str = f"{nb_pdfs} PDF caviardé(s) ({nb_zones} zone(s) masquée(s))"
        self.status_var.set(f"{summary}.")
        messagebox.showinfo("Caviardage PDF terminé", f"{summary} :\n{out_dir}")
        self._open_path_in_os(out_dir)  # type: ignore[attr-defined]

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

    def _resolve_lawyer_selected_set(self, ini_path: str) -> Optional[Set[str]]:
        """Résout la liste des pièces filtrées par l'IA pour le Pack Avocat."""
        if self.lawyer_filter_mode_var.get() != "ai_list":  # type: ignore[attr-defined]
            return None
        raw_list: str = self.txt_ai_pieces_list.get("1.0", "end-1c").strip()  # type: ignore[attr-defined]
        selected_set = self.controller.resolve_ai_selected_extracted_files(
            ini_path, raw_list
        )
        if not selected_set:
            messagebox.showwarning(
                "Aucune pièce reconnue", "Aucun chemin valide trouvé."
            )
            return set()
        return selected_set

    def _export_lawyer_pack(self) -> None:
        """Génère le Pack Avocat Nominatif en arrière-plan."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or getattr(self, "_lawyer_pack_running", False):
            return
        selected_set = self._resolve_lawyer_selected_set(ini_path)
        if selected_set is not None and not selected_set:
            return
        paths = self.controller.resolve_workspace_paths(ini_path)
        cfg = PipelineConfig(ini_path)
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
            bg_fn = self._set_background_task  # type: ignore[attr-defined]
            bg_fn("lawyer_pack", "Génération du Pack Avocat...")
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
                self.after(  # type: ignore[attr-defined]
                    0, lambda: self._finish_lawyer_pack_export(cnt, folder, err)
                )
            except (RuntimeError, tk.TclError):
                pass
