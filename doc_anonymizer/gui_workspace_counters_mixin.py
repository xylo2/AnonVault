# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Actualisation des compteurs et du tableau des sources (Étape 1)."""

import os
import tkinter as tk
from typing import Any


class GuiWorkspaceCountersMixin:
    """Met à jour les compteurs de pièces, les liens externes et l'alerte ZIP."""

    controller: Any
    current_ini_var: tk.StringVar

    def _ensure_documents_page_ready(self) -> None:
        """Garantit que les widgets de l'Étape 1 sont initialisés."""
        if hasattr(self, "_ensure_page_built"):
            self._ensure_page_built("documents")  # type: ignore[attr-defined]

    def _refresh_workspace_counters(self) -> None:
        """Actualise le tableau des sources et les compteurs de pièces."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        self._ensure_documents_page_ready()
        paths = self.controller.resolve_workspace_paths(ini_path)
        src_dir, c_dir = paths["sources_dir"], paths["input_contacts_dir"]
        sms_dir = os.path.abspath(os.path.join(src_dir, "sms_exports"))
        chat_dir = os.path.abspath(os.path.join(src_dir, "chat_exports"))
        raw_docs_count = sms_count = chats_count = 0
        if os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                vis_cnt: int = sum(1 for fn in files if not fn.startswith("."))
                abs_r: str = os.path.abspath(root_p)
                if abs_r.startswith(sms_dir):
                    sms_count += vis_cnt
                elif abs_r.startswith(chat_dir):
                    chats_count += vis_cnt
                else:
                    raw_docs_count += vis_cnt
        linked_files, missing_links = self.controller.expand_linked_files(ini_path)
        self._render_links_tree(ini_path)
        contacts_count: int = (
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
        total_count: int = (
            raw_docs_count
            + sms_count
            + chats_count
            + contacts_count
            + len(linked_files)
        )
        missing_note: str = (
            f" • {len(missing_links)} support(s) débranché(s)" if missing_links else ""
        )
        if hasattr(self, "docs_summary_var"):
            self.docs_summary_var.set(  # type: ignore[attr-defined]
                f"Pièces de l'affaire : {total_count} fichier(s) ({raw_docs_count} "
                f"interne(s), {len(linked_files)} référencé(s), {contacts_count} "
                f"carnet(s), {sms_count} SMS, {chats_count} chat(s){missing_note})."
            )
        self._update_zip_warning_banner(ini_path)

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

    def _update_zip_warning_banner(self, ini_path: str) -> None:
        """Affiche ou masque la bannière d'avertissement sur les archives .zip."""
        zips = self.controller.detect_zip_files(ini_path)
        if zips:
            names: str = ", ".join(os.path.basename(z) for z in zips[:4])
            if hasattr(self, "zip_warning_var"):
                self.zip_warning_var.set(  # type: ignore[attr-defined]
                    f"ATTENTION — ARCHIVE .ZIP DÉTECTÉE : {names}.\n"
                    "Par sécurité, les archives .zip ne sont jamais décompressées "
                    "automatiquement. Veuillez faire un clic droit -> Extraire tout."
                )
            if getattr(self, "lbl_zip_warning", None) is not None:
                self.lbl_zip_warning.pack(anchor="w", fill="x", pady=(8, 0))  # type: ignore[attr-defined]
        elif getattr(self, "lbl_zip_warning", None) is not None:
            self.lbl_zip_warning.pack_forget()  # type: ignore[attr-defined]
