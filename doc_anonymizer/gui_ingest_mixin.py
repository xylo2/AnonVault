# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_ingest_mixin.py."""
import os
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, List
from doc_anonymizer.gui_source_preview_dialog import (
    SourceFilePreviewDialog,
    extract_source_preview_lines,
)
from doc_anonymizer.gui_step1_prewarm_mixin import GuiStep1PrewarmMixin
from doc_anonymizer.gui_workspace_counters_mixin import GuiWorkspaceCountersMixin


class GuiIngestMixin(GuiStep1PrewarmMixin, GuiWorkspaceCountersMixin):
    """Gestion de l'ajout de pièces, du glisser-déposer et du pré-scan."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    @staticmethod
    def _open_path_in_os(target_path: str) -> None:
        """Ouvre un fichier ou un dossier dans l'explorateur du système."""
        if not target_path or not os.path.exists(target_path):
            return
        try:
            if os.name == "nt":
                os.startfile(target_path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", target_path])
            else:
                subprocess.Popen(["xdg-open", target_path])
        except Exception:
            pass

    def _open_workspace_folder(self, path_key: str) -> None:
        """Ouvre un sous-dossier du workspace actif."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        paths_map = self.controller.resolve_workspace_paths(ini_path)
        folder: str = paths_map.get(path_key, "")
        if folder:
            os.makedirs(folder, exist_ok=True)
            self._open_path_in_os(folder)

    def _enable_windows_drag_and_drop(self) -> None:
        """Active la réception de fichiers glissés-déposés sous Windows."""
        if os.name != "nt" or getattr(self, "_closing", False):
            return
        try:
            import ctypes
            hwnd: int = int(self.winfo_id())  # type: ignore[attr-defined]
            ctypes.windll.shell32.DragAcceptFiles(hwnd, True)
        except Exception:
            pass
    def _link_external_files(self) -> None:
        """Ouvre un sélecteur de fichiers et les référence ou copie."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            messagebox.showwarning(
                "Dossier requis",
                "Veuillez d'abord ouvrir ou créer un dossier à l'étape 0.",
            )
            return
        files = filedialog.askopenfilenames(
            title="Sélectionner des fichiers à ajouter à l'affaire"
        )
        if files:
            self._ingest_selected_paths(list(files))

    def _link_external_folder(self) -> None:
        """Ouvre un sélecteur de dossier et le référence ou copie."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            messagebox.showwarning(
                "Dossier requis",
                "Veuillez d'abord ouvrir ou créer un dossier à l'étape 0.",
            )
            return
        folder = filedialog.askdirectory(
            title="Sélectionner un dossier de pièces"
        )
        if folder:
            self._ingest_selected_paths([folder])

    def _select_all_linked_sources(self, _event: object = None) -> str:
        """Sélectionne toutes les références externes dans links_tree (Ctrl+A)."""
        if hasattr(self, "links_tree"):
            children = self.links_tree.get_children()  # type: ignore[attr-defined]
            if children:
                self.links_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _preview_selected_linked_source(self, _event: object = None) -> None:
        """Ouvre l'aperçu des 20 premières lignes du fichier sélectionné."""
        if not hasattr(self, "links_tree"):
            return
        sel = self.links_tree.selection()  # type: ignore[attr-defined]
        if not sel:
            return
        vals = self.links_tree.item(next(iter(sel)), "values")  # type: ignore[attr-defined]
        if len(vals) < 4:
            return
        target_p: str = str(vals[3])
        if not target_p or os.path.isdir(target_p):
            return
        lines: List[str] = extract_source_preview_lines(target_p, max_lines=20)
        SourceFilePreviewDialog(self, target_p, lines)  # type: ignore[arg-type]
    def _open_selected_linked_source(self) -> None:
        """Ouvre dans l'explorateur chaque source externe sélectionnée."""
        if not hasattr(self, "links_tree"):
            return
        opened_dirs: set[str] = set()
        for iid in self.links_tree.selection():  # type: ignore[attr-defined]
            vals = self.links_tree.item(iid, "values")  # type: ignore[attr-defined]
            if len(vals) >= 4:
                _, _, _, raw_target = vals[:4]
                target_p: str = str(raw_target)
                if target_p:
                    dest: str = (
                        target_p
                        if os.path.isdir(target_p)
                        else os.path.dirname(target_p)
                    )
                    if dest not in opened_dirs:
                        opened_dirs.add(dest)
                        self._open_path_in_os(dest)

    def _remove_selected_linked_source(self) -> None:
        """Retire du dossier toutes les références externes sélectionnées."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not hasattr(self, "links_tree"):
            return
        removed_count: int = 0
        for iid in list(self.links_tree.selection()):  # type: ignore[attr-defined]
            vals = self.links_tree.item(iid, "values")  # type: ignore[attr-defined]
            if len(vals) >= 4:
                _, _, _, raw_target = vals[:4]
                if raw_target and self.controller.remove_linked_source(
                    ini_path, str(raw_target)
                ):
                    removed_count += 1
        if removed_count > 0:
            self._prewarm_cache_result = None
            self._refresh_workspace_counters()
            self.status_var.set(
                f"{removed_count} référence(s) externe(s) retirée(s)."
            )

    def _ingest_selected_paths(self, paths_list: List[str]) -> None:
        """Référence ou copie les éléments sélectionnés et lance le pré-scan."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not paths_list:
            return
        has_ext: bool = False
        for target_p in paths_list:
            is_ext, _ = self.controller.inspect_storage_location(ini_path, target_p)
            if is_ext:
                has_ext = True
                break
        copy_ext: bool = (
            messagebox.askyesno(
                "Support externe détecté",
                "Certains éléments se trouvent sur un support externe ou réseau.\n\n"
                "Voulez-vous les COPIER dans le dossier du PC (recommandé) ?\n"
                "Cliquez sur Non pour les référencer sur place.",
            )
            if has_ext
            else False
        )
        added_links, copied_local = self.controller.register_or_copy_sources(
            ini_path, paths_list, copy_external=copy_ext
        )
        self._prewarm_cache_result = None
        self.status_var.set(
            f"Ajout terminé : {added_links} référence(s), {copied_local} copie(s)."
        )
        self._refresh_workspace_counters()
        self._trigger_silent_prewarm(force=True)
