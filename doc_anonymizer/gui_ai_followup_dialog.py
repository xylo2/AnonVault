# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Fenêtre modale de génération d'une requête IA de suivi (Étape 9)."""

import tkinter as tk
from tkinter import messagebox
from typing import Callable, List
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_card,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")
from text_anonymizer import AiFollowupPromptBuilder  # noqa: E402


class AiFollowupPromptDialog(tk.Toplevel):
    """Assistant interactif pour relancer l'IA avec des pièces complémentaires."""

    def __init__(
        self,
        parent: tk.Misc,
        raw_ai_text: str,
        recent_batches: List[str],
        on_anonymize_notes: Callable[[str], str],
    ) -> None:
        """Initialise la modale et génère l'aperçu initial de la requête."""
        super().__init__(parent)
        self.title("Assistant — Générer une requête IA de suivi")
        self.geometry("860x620")
        self.minsize(680, 480)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._raw_ai_text: str = raw_ai_text
        self._recent_batches: List[str] = list(recent_batches)
        self._on_anonymize_notes = on_anonymize_notes
        self._build_ui()
        self._regenerate_preview()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _build_header_and_footer(self) -> tk.Frame:
        """Construit l'en-tête, la zone centrale et les boutons de pied de page."""
        hdr = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=18, pady=12)
        hdr.pack(fill="x")
        lbl_h = tk.Label(
            hdr,
            text="Assistant de relance IA — Compléter le dossier sans fuite de données",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        lbl_h.pack(anchor="w")
        register_scalable_font(lbl_h, "Segoe UI", 11, "bold")
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=16, pady=12)
        body.pack(fill="both", expand=True)
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=16, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="secondary"
        ).pack(side="right")
        make_styled_button(
            footer,
            text="Copier la requête de suivi",
            command=self._copy_prompt,
            variant="primary",
        ).pack(side="left")
        return body

    def _build_ui(self) -> None:
        """Construit les zones de saisie des précisions et d'aperçu."""
        body = self._build_header_and_footer()
        card_in = make_card(
            body,
            title="1. Précisions ou contexte complémentaire à transmettre (optionnel)",
            subtitle="Tout nom ou téléphone saisi ici est anonymisé avant insertion.",
            accent_color="#2563eb",
        )
        self.txt_notes = tk.Text(
            card_in,
            height=3,
            wrap="word",
            font=("Segoe UI", scaled_size(9)),
            bg="#ffffff",
            fg=UI_COLORS["text"],
            relief="solid",
            bd=1,
            padx=8,
            pady=6,
        )
        self.txt_notes.pack(fill="x", pady=(0, 6))
        self.txt_notes.bind("<KeyRelease>", lambda _e: self._regenerate_preview())
        card_out = make_card(
            body,
            title="2. Requête IA de suivi prête à copier",
            accent_color="#059669",
        )
        self.txt_preview = tk.Text(
            card_out,
            height=11,
            wrap="word",
            font=("Segoe UI", scaled_size(9)),
            bg="#ffffff",
            fg=UI_COLORS["text"],
            relief="solid",
            bd=1,
            padx=10,
            pady=8,
        )
        self.txt_preview.pack(fill="both", expand=True)

    def _regenerate_preview(self) -> None:
        """Actualise le texte de relance en anonymisant les précisions saisies."""
        raw_notes: str = self.txt_notes.get("1.0", "end-1c").strip()
        safe_notes: str = self._on_anonymize_notes(raw_notes) if raw_notes else ""
        prompt: str = AiFollowupPromptBuilder.build_followup_prompt(
            self._raw_ai_text,
            new_batch_files=self._recent_batches,
            extra_notes=safe_notes,
        )
        self.txt_preview.delete("1.0", "end")
        self.txt_preview.insert("1.0", prompt)

    def _copy_prompt(self) -> None:
        """Copie la requête générée dans le presse-papiers."""
        txt: str = self.txt_preview.get("1.0", "end-1c").strip()
        if txt:
            self.clipboard_clear()
            self.clipboard_append(txt)
            messagebox.showinfo(
                "Copié",
                "La requête IA de suivi a été copiée dans le presse-papiers.",
                parent=self,
            )
