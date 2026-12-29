# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Actualisation des compteurs et du tableau des sources (Étape 1)."""

import os
import sys
import threading
import tkinter as tk
from typing import Any, List, Tuple


class GuiWorkspaceCountersMixin:
    """Met à jour les compteurs de pièces, les liens externes et l'alerte ZIP."""

    controller: Any
    current_ini_var: tk.StringVar

    def _ensure_documents_page_ready(self) -> None:
        """Garantit que les widgets de l'Étape 1 sont initialisés."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("documents")  # type: ignore[attr-defined]

    def _scan_workspace_counts_sync(
        self, ini_path: str
    ) -> Tuple[int, int, int, int, int, int, List[str]]:
        """Calcule les compteurs de fichiers et détecte les .zip sur disque."""
        paths = self.controller.resolve_workspace_paths(ini_path)
        src_dir, c_dir = paths["sources_dir"], paths["input_contacts_dir"]
        sms_dir = os.path.abspath(os.path.join(src_dir, "sms_exports"))
        chat_dir = os.path.abspath(os.path.join(src_dir, "chat_exports"))
        raw_docs = sms_cnt = chats_cnt = 0
        if os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                vis_cnt: int = sum(1 for fn in files if not fn.startswith("."))
                abs_r: str = os.path.abspath(root_p)
                if abs_r.startswith(sms_dir):
                    sms_cnt += vis_cnt
                elif abs_r.startswith(chat_dir):
                    chats_cnt += vis_cnt
                else:
                    raw_docs += vis_cnt
        linked_files, missing_links = self.controller.expand_linked_files(ini_path)
        contacts_cnt: int = (
            len(
                [
                    fn
                    for fn in os.listdir(c_dir)
                    if not fn.startswith(".") and fn.lower().endswith((".csv", ".vcf"))
                ]
            )
            if os.path.isdir(c_dir)
            else 0
        )
        zips: List[str] = self.controller.detect_zip_files(ini_path)
        return (
            raw_docs,
            len(linked_files),
            contacts_cnt,
            sms_cnt,
            chats_cnt,
            len(missing_links),
            zips,
        )

    def _apply_workspace_counts_ui(
        self,
        ini_path: str,
        stats: Tuple[int, int, int, int, int, int, List[str]],
    ) -> None:
        """Applique les compteurs calculés et la bannière ZIP à l'Étape 1."""
        if self.current_ini_var.get() != ini_path:
            return
        raw_d, linked_n, contacts_n, sms_n, chats_n, missing_n, zips = stats
        total_n: int = raw_d + sms_n + chats_n + contacts_n + linked_n
        missing_note: str = (
            f" • {missing_n} support(s) débranché(s)" if missing_n else ""
        )
        if hasattr(self, "docs_summary_var"):
            self.docs_summary_var.set(  # type: ignore[attr-defined]
                f"Pièces de l'affaire : {total_n} fichier(s) ({raw_d} "
                f"interne(s), {linked_n} référencé(s), {contacts_n} "
                f"carnet(s), {sms_n} SMS, {chats_n} chat(s){missing_note})."
            )
        self._apply_zip_warning_list(zips)

    def _refresh_workspace_counters(self) -> None:
        """Actualise le tableau des sources et lance le comptage non bloquant."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        self._ensure_documents_page_ready()
        self._render_links_tree(ini_path)
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_workspace_counts_ui(
                ini_path, self._scan_workspace_counts_sync(ini_path)
            )
            return

        def _worker() -> None:
            """Calcule les compteurs de l'Étape 1 en arrière-plan."""
            try:
                res = self._scan_workspace_counts_sync(ini_path)
            except Exception:
                return
            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(  # type: ignore[attr-defined]
                        0, lambda: self._apply_workspace_counts_ui(ini_path, res)
                    )
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def _render_links_tree(self, ini_path: str) -> None:
        """Remplit le Treeview des références externes de l'Étape 1."""
        if not hasattr(self, "links_tree"):
            return
        tree = self.links_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("ok", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("missing", background="#fef2f2", foreground="#991b1b")
        for idx, it in enumerate(self.controller.list_linked_sources(ini_path)):
            full_p: str = str(it.get("path") or "")
            exists: bool = os.path.exists(full_p)
            lbl_s: str = "✓ Actif" if exists else "✕ Déconnecté"
            base_n: str = os.path.basename(full_p.rstrip("\\/")) or full_p
            tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(lbl_s, str(it.get("storage") or "Local"), base_n, full_p),
                tags=("ok" if exists else "missing",),
            )

    def _apply_zip_warning_list(self, zips: List[str]) -> None:
        """Affiche ou masque la bannière d'avertissement sur les archives .zip."""
        me: Any = self
        if zips:
            names: str = ", ".join(os.path.basename(z) for z in zips[:4])
            if hasattr(self, "zip_warning_var"):
                me.zip_warning_var.set(
                    f"ATTENTION — ARCHIVE .ZIP DÉTECTÉE : {names}.\n"
                    "Par sécurité, les archives .zip ne sont jamais décompressées "
                    "automatiquement. Veuillez faire un clic droit -> Extraire tout."
                )
            if getattr(self, "lbl_zip_warning", None) is not None:
                me.lbl_zip_warning.pack(anchor="w", fill="x", pady=(8, 0))
        elif getattr(self, "lbl_zip_warning", None) is not None:
            me.lbl_zip_warning.pack_forget()

    def _update_zip_warning_banner(self, ini_path: str) -> None:
        """Détecte les .zip et met à jour la bannière d'avertissement."""
        self._apply_zip_warning_list(self.controller.detect_zip_files(ini_path))
