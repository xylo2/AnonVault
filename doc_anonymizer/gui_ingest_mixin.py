# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_ingest_mixin.py."""
import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, List


class GuiIngestMixin:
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
        """Sélectionne toutes les références externes affichées dans links_tree (Ctrl+A)."""
        if hasattr(self, "links_tree"):
            children = self.links_tree.get_children()  # type: ignore[attr-defined]
            if children:
                self.links_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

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
                if raw_target and self.controller.remove_linked_source(ini_path, str(raw_target)):
                    removed_count += 1
        if removed_count > 0:
            self._prewarm_cache_result = None
            self._refresh_workspace_counters()  # type: ignore[attr-defined]
            self.status_var.set(f"{removed_count} référence(s) externe(s) retirée(s).")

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
        self._refresh_workspace_counters()  # type: ignore[attr-defined]
        self._trigger_silent_prewarm(force=True)

    def _update_step1_bg_label(self, detail: str, token: int = 0) -> None:
        """Met à jour la barre globale d'arrière-plan si le jeton est actif."""
        if getattr(self, "_closing", False):
            return
        if token and token != getattr(self, "_step1_scan_token", 0):
            return
        tasks = getattr(self, "_bg_tasks", {})
        self._bg_tasks = tasks
        if detail:
            tasks["step1_scan"] = detail
        else:
            tasks.pop("step1_scan", None)
        if not hasattr(self, "_refresh_global_bg_status"):
            return
        if threading.current_thread() is threading.main_thread():
            self._refresh_global_bg_status()  # type: ignore[attr-defined]
        elif hasattr(self, "after"):
            try:
                self.after(0, self._refresh_global_bg_status)  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

    def _current_workspace_sig(self, ini_path: str) -> str:
        """Calcule la signature courante des sources d'un espace de travail."""
        paths = self.controller.resolve_workspace_paths(ini_path)
        return self.controller.ws_manager.compute_sources_signature(paths)
    def _run_step1_scan_worker(self, ini_path: str, token: int = 0) -> None:
        """Classe les fichiers déposés et recherche les doublons en arrière-plan."""
        moved_c = moved_s = 0
        dups: List[Any] = []
        try:
            self._update_step1_bg_label(
                "Étape 1 : classement des carnets, SMS et messageries...", token
            )
            moved_c, moved_s, dups = (
                self.controller.ws_manager.scan_workspace_step1(ini_path)
            )
        except Exception:
            dups = []
        if token and token != getattr(self, "_step1_scan_token", 0):
            return
        post_sig: str = self._current_workspace_sig(ini_path)
        self._step1_scanning_ini = ""
        self._prewarm_cache_result = (ini_path, post_sig, moved_c, moved_s, dups)
        self._update_step1_bg_label("", token)

        def _finish_ui() -> None:
            """Rafraîchit les compteurs, l'en-tête et l'écran actif."""
            if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
                return
            self.duplicate_filter_items = list(dups)
            if hasattr(self, "_sync_header_and_sidebar"):
                self._sync_header_and_sidebar()  # type: ignore[attr-defined]
            if hasattr(self, "_refresh_workspace_counters"):
                self._refresh_workspace_counters()  # type: ignore[attr-defined]
            cur_page: str = getattr(self, "active_page_key", "")
            if cur_page == "setup" and hasattr(self, "_refresh_contact_filter_list"):
                self._refresh_contact_filter_list()  # type: ignore[attr-defined]
            elif cur_page == "sms" and hasattr(self, "_refresh_sms_number_list"):
                self._refresh_sms_number_list()  # type: ignore[attr-defined]
            elif cur_page == "chats" and hasattr(self, "_refresh_chat_filter_list"):
                self._refresh_chat_filter_list()  # type: ignore[attr-defined]
            elif cur_page == "duplicates" and dups:
                if hasattr(self, "_render_duplicate_filter_tree"):
                    self._render_duplicate_filter_tree()  # type: ignore[attr-defined]

        is_sync: bool = getattr(self, "_sync_docs_tasks", False) and not getattr(
            self, "_force_async_bg", False
        )
        if is_sync:
            _finish_ui()
        elif not getattr(self, "_closing", False) and hasattr(self, "after"):
            try:
                self.after(0, _finish_ui)  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

    def _trigger_silent_prewarm(self, force: bool = False) -> None:
        """Déclenche l'analyse silencieuse de l'étape 1 sans bloquer l'UI."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path or not os.path.isfile(ini_path):
            return
        cur_sig: str = self._current_workspace_sig(ini_path)
        cached = getattr(self, "_prewarm_cache_result", None)
        if not force and isinstance(cached, tuple) and len(cached) == 5:
            c_ini, c_sig, _, _, _ = cached
            if c_ini == ini_path and c_sig == cur_sig:
                return
        if not force and getattr(self, "_step1_scanning_ini", "") == ini_path:
            return
        token: int = int(getattr(self, "_step1_scan_token", 0)) + 1
        self._step1_scan_token = token
        self._step1_scanning_ini = ini_path
        self._update_step1_bg_label(
            "Étape 1 : analyse des pièces déposées en cours...", token
        )
        is_sync: bool = getattr(self, "_sync_docs_tasks", False) and not getattr(
            self, "_force_async_bg", False
        )
        if is_sync:
            self._run_step1_scan_worker(ini_path, token)
            return
        threading.Thread(
            target=self._run_step1_scan_worker, args=(ini_path, token), daemon=True
        ).start()

    def _advance_from_documents(self) -> None:
        """Passe immédiatement vers Doublons (si détectés) ou Contacts."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        cur_sig: str = self._current_workspace_sig(ini_path)
        cached = getattr(self, "_prewarm_cache_result", None)
        cache_hit: bool = False
        dups: List[Any] = []
        if isinstance(cached, tuple) and len(cached) == 5:
            c_ini, c_sig, _, _, c_dups = cached
            if c_ini == ini_path and c_sig == cur_sig:
                dups = list(c_dups)
                cache_hit = True
        if not cache_hit:
            if getattr(self, "_sync_docs_tasks", False):
                _, _, dups = self.controller.ws_manager.scan_workspace_step1(ini_path)
                self._refresh_workspace_counters()  # type: ignore[attr-defined]
            else:
                self._trigger_silent_prewarm()
        self.duplicate_filter_items = dups
        if dups:
            self._show_page("duplicates")  # type: ignore[attr-defined]
        else:
            self._show_page("setup")  # type: ignore[attr-defined]
