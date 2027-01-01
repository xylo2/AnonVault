# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Mixin gérant les requêtes IA, le caviardage PDF et le Pack Avocat."""

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.batch_splitter import summarize_batch_folders
from doc_anonymizer.config_manager import PipelineConfig


class GuiLawyerPackMixin:
    """Actions d'export IA, de caviardage PDF et du Pack Avocat."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    workflow_mode: str

    def _refresh_export_ia_batches(self) -> None:
        """Actualise le sélecteur des répertoires batch_XX et leur poids en tokens."""
        if not hasattr(self, "export_batch_dropdown"):
            return
        ini_path: str = self.current_ini_var.get()
        results_dir: str = (
            self.controller.resolve_workspace_paths(ini_path)["results_dir"]
            if ini_path
            else ""
        )
        batches: List[Dict[str, Any]] = summarize_batch_folders(results_dir)
        self._export_batches_map: Dict[str, Dict[str, Any]] = {}
        options: List[str] = []
        for idx, info in enumerate(batches, start=1):
            tok_fmt: str = f"{int(info['tokens']):,}".replace(",", " ")
            label: str = (
                f"{info['name']} ({idx}/{len(batches)}) — "
                f"{info['file_count']} fichier(s) (~{tok_fmt} tokens)"
            )
            self._export_batches_map[label] = info
            options.append(label)
        if not options:
            options = ["Aucun lot généré pour l'instant"]
        dd = self.export_batch_dropdown  # type: ignore[attr-defined]
        if hasattr(dd, "set_values"):
            dd.set_values(options)
        elif hasattr(dd, "configure"):
            try:
                dd.configure(values=options)
            except tk.TclError:
                pass
        choice_var = self.export_batch_choice_var  # type: ignore[attr-defined]
        if choice_var.get() not in options:
            choice_var.set(options[0])

    def _open_selected_export_batch(self) -> None:
        """Ouvre le répertoire batch_XX sélectionné à l'Étape 8."""
        self._refresh_export_ia_batches()
        choice: str = self.export_batch_choice_var.get()  # type: ignore[attr-defined]
        info = getattr(self, "_export_batches_map", {}).get(choice)
        if not info:
            self._open_workspace_folder("results_dir")  # type: ignore[attr-defined]
            return
        self._open_path_in_os(info["path"])  # type: ignore[attr-defined]

    def _copy_prompt_with_selected_batch(self) -> None:
        """Copie la requête IA pré-remplie avec l'identifiant du lot choisi."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        self._refresh_export_ia_batches()
        preview = self.txt_prompt_preview  # type: ignore[attr-defined]
        base_txt: str = preview.get("1.0", "end-1c").strip()
        if not base_txt:
            return
        choice: str = self.export_batch_choice_var.get()  # type: ignore[attr-defined]
        batches_map: Dict[str, Dict[str, Any]] = getattr(
            self, "_export_batches_map", {}
        )
        info = batches_map.get(choice)
        total_lots: int = max(1, len(batches_map))
        if info:
            lot_idx: int = list(batches_map.keys()).index(choice) + 1
            header: str = (
                f"[TRANSMISSION DU LOT {info['name']} ({lot_idx}/{total_lots}) — "
                f"{info['file_count']} fichier(s), ~{info['tokens']} tokens]\n\n"
            )
            final_txt: str = f"{header}{base_txt}"
        else:
            final_txt = base_txt
        self.clipboard_clear()  # type: ignore[attr-defined]
        self.clipboard_append(final_txt)  # type: ignore[attr-defined]
        self.status_var.set("Requête IA pré-remplie avec le lot copiée !")
        messagebox.showinfo("Copié", "La requête IA avec le lot a été copiée.")

    def _update_export_mode_visibility(self) -> None:
        """Affiche le panneau d'export correspondant au mode actif."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        self.frame_export_ia.pack_forget()  # type: ignore[attr-defined]
        self.frame_export_lawyer.pack_forget()  # type: ignore[attr-defined]
        if self.workflow_mode == "lawyer":
            target = self.frame_export_lawyer  # type: ignore[attr-defined]
        else:
            self._refresh_export_ia_batches()
            target = self.frame_export_ia  # type: ignore[attr-defined]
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
            preview = self.txt_prompt_preview  # type: ignore[attr-defined]
            preview.delete("1.0", "end")
            preview.insert("1.0", body)

    def _copy_selected_prompt(self) -> None:
        """Copie la requête IA affichée dans le presse-papiers."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("export")  # type: ignore[attr-defined]
        preview = self.txt_prompt_preview  # type: ignore[attr-defined]
        txt: str = preview.get("1.0", "end-1c").strip()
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
        pieces_box = self.txt_ai_pieces_list  # type: ignore[attr-defined]
        raw_list: str = pieces_box.get("1.0", "end-1c").strip()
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
        dedup_var = getattr(self, "lawyer_dedup_history_var", None)
        dedup_hist: bool = bool(dedup_var.get()) if dedup_var is not None else True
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
                deduplicate_email_history=dedup_hist,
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
