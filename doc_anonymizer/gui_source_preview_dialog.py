# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Modale d'aperçu rapide des 20 premières lignes d'une pièce (Étape 1)."""

import os
import tkinter as tk
from tkinter import ttk
from typing import List, Tuple
from doc_anonymizer.doc_extractor_bridge import DocumentExtractor
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)

_PLAIN_EXTS: Tuple[str, ...] = (
    ".txt",
    ".md",
    ".csv",
    ".log",
    ".json",
    ".xml",
    ".ics",
    ".vtt",
)


def extract_source_preview_lines(file_path: str, max_lines: int = 20) -> List[str]:
    """Extrait jusqu'à max_lines lignes lisibles depuis un fichier source."""
    if not file_path or not os.path.isfile(file_path):
        return ["Fichier introuvable ou inaccessible."]
    raw_text: str = ""
    ext: str = os.path.splitext(file_path)[1].lower()
    if ext not in _PLAIN_EXTS:
        try:
            res = DocumentExtractor().extract_file(file_path)
            raw_text = "\n".join(doc.content for doc in res.documents if doc.content)
        except Exception:
            raw_text = ""
    if not raw_text.strip():
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as fh:
                raw_text = fh.read(16384)
        except Exception:
            return ["Aperçu texte indisponible pour ce format binaire."]
    lines: List[str] = [
        ln.rstrip()
        for ln in raw_text.splitlines()
        if ln.strip() and set(ln.strip()) not in ({"="}, {"-"})
    ]
    return lines[:max_lines] if lines else ["Aucun texte extractible dans cette pièce."]


class SourceFilePreviewDialog(tk.Toplevel):
    """Fenêtre modale affichant les 20 premières lignes d'un fichier déposé."""

    def __init__(self, parent: tk.Misc, file_path: str, lines: List[str]) -> None:
        """Initialise la modale d'aperçu en lecture seule."""
        super().__init__(parent)
        name: str = os.path.basename(file_path) or file_path
        self.title(f"Aperçu rapide (20 premières lignes) — {name}")
        self.geometry("780x480")
        self.minsize(600, 380)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._build_ui(name, file_path, lines)
        self.bind("<Escape>", lambda _e: self.destroy())

    def _build_ui(self, name: str, file_path: str, lines: List[str]) -> None:
        """Construit l'en-tête, le texte défilant et le bouton Fermer."""
        top = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=16, pady=10)
        top.pack(fill="x")
        lbl_t = tk.Label(
            top,
            text=f"Pièce : {name}",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(10), "bold"),
            anchor="w",
        )
        lbl_t.pack(anchor="w")
        register_scalable_font(lbl_t, "Segoe UI", 10, "bold")
        lbl_p = tk.Label(
            top,
            text=file_path,
            bg=UI_COLORS["sidebar"],
            fg="#94a3b8",
            font=("Segoe UI", scaled_size(8)),
            anchor="w",
        )
        lbl_p.pack(anchor="w", pady=(2, 0))
        register_scalable_font(lbl_p, "Segoe UI", 8, "normal")

        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=12)
        body.pack(fill="both", expand=True)
        self.txt_preview = tk.Text(
            body,
            wrap="word",
            font=("Consolas", scaled_size(9)),
            bg="#ffffff",
            fg=UI_COLORS["text"],
            relief="solid",
            bd=1,
            padx=12,
            pady=10,
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=self.txt_preview.yview)
        self.txt_preview.configure(yscrollcommand=sb.set)
        self.txt_preview.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        register_scalable_font(self.txt_preview, "Consolas", 9, "normal")
        self.txt_preview.insert("1.0", "\n".join(lines))
        self.txt_preview.configure(state="disabled")

        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="primary"
        ).pack(side="right")
