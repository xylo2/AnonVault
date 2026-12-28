# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Fenêtres modales d'audit Avant/Après et réexport du guide d'exportation."""

import tkinter as tk
from typing import Callable, Dict, List, Optional, Tuple
from doc_anonymizer.gui_export_guide_dialog import ExportGuideDialog
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)

__all__ = ["BeforeAfterPreviewDialog", "ExportGuideDialog"]


class BeforeAfterPreviewDialog(tk.Toplevel):
    """Fenêtre côte à côte (Avant / Après) pour vérifier un nom détecté."""

    def __init__(
        self,
        parent: tk.Misc,
        candidate: str,
        proposed_alias: str,
        occurrences: List[Dict[str, str]],
        on_approve: Optional[Callable[[], None]] = None,
        on_exclude: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initialise la fenêtre modale de comparaison Avant / Après."""
        super().__init__(parent)
        self.title(f"Vérification contextuelle Avant / Après — « {candidate} »")
        self.geometry("940x560")
        self.minsize(760, 440)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._on_approve = on_approve
        self._on_exclude = on_exclude
        self._build_header(candidate, proposed_alias, len(occurrences))
        self._build_panes()
        self._populate_occurrences(candidate, proposed_alias, occurrences)
        self._build_footer(on_approve, on_exclude)

    def _build_header(
        self, candidate: str, proposed_alias: str, occ_count: int
    ) -> None:
        """Construit le bandeau supérieur avec le terme détecté et son alias."""
        top = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=18, pady=12)
        top.pack(fill="x")
        lbl_t = tk.Label(
            top,
            text=f"Terme détecté : « {candidate} »   ->   Remplacement : «"
            f" {proposed_alias} »",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(10), "bold"),
        )
        lbl_t.pack(anchor="w")
        register_scalable_font(lbl_t, "Segoe UI", 10, "bold")
        lbl_sub = tk.Label(
            top,
            text=f"{occ_count} passage(s) trouvé(s) dans les textes extraits.",
            bg=UI_COLORS["sidebar"],
            fg="#94a3b8",
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))
        register_scalable_font(lbl_sub, "Segoe UI", 8, "normal")

    def _build_panes(self) -> None:
        """Construit les deux panneaux texte côte à côte Avant / Après."""
        panes = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=12)
        panes.pack(fill="both", expand=True)
        panes.columnconfigure(0, weight=1)
        panes.columnconfigure(1, weight=1)
        panes.rowconfigure(1, weight=1)
        lbl_av = tk.Label(
            panes,
            text="AVANT (Texte extrait original)",
            bg="#fee2e2",
            fg="#991b1b",
            font=("Segoe UI", scaled_size(9), "bold"),
            pady=6,
        )
        lbl_av.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        register_scalable_font(lbl_av, "Segoe UI", 9, "bold")
        lbl_ap = tk.Label(
            panes,
            text="APRÈS (Résultat si vous masquez ce nom)",
            bg="#dcfce7",
            fg="#166534",
            font=("Segoe UI", scaled_size(9), "bold"),
            pady=6,
        )
        lbl_ap.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        register_scalable_font(lbl_ap, "Segoe UI", 9, "bold")
        self.txt_before = self._make_preview_text(panes, 0, (0, 6))
        self.txt_after = self._make_preview_text(panes, 1, (6, 0))
        self.txt_before.tag_configure(
            "hit",
            background="#fde047",
            foreground="#0f172a",
            font=("Consolas", scaled_size(9), "bold"),
        )
        self.txt_after.tag_configure(
            "rep",
            background="#bbf7d0",
            foreground="#14532d",
            font=("Consolas", scaled_size(9), "bold"),
        )

    @staticmethod
    def _make_preview_text(
        parent: tk.Frame, col: int, padx: Tuple[int, int]
    ) -> tk.Text:
        """Instancie une zone de texte configurée pour l'aperçu Avant/Après."""
        widget = tk.Text(
            parent,
            wrap="word",
            font=("Consolas", scaled_size(9)),
            bg="#ffffff",
            fg="#0f172a",
            relief="solid",
            bd=1,
            padx=10,
            pady=8,
        )
        widget.grid(row=1, column=col, sticky="nsew", padx=padx)
        register_scalable_font(widget, "Consolas", 9, "normal")
        return widget

    def _populate_occurrences(
        self, candidate: str, proposed_alias: str, occurrences: List[Dict[str, str]]
    ) -> None:
        """Remplit les panneaux Avant et Après avec surlignage des occurrences."""
        if not occurrences:
            self.txt_before.insert(
                "1.0",
                "Aucune occurrence exacte trouvée dans les transcriptions actuelles.",
            )
            self.txt_after.insert("1.0", "Aucun aperçu disponible.")
        else:
            terms_to_highlight: List[str] = [candidate]
            for idx, occ in enumerate(occurrences[:15], start=1):
                header: str = (
                    f"--- Passage {idx} ({occ['file_label']}, ligne {occ['line_num']})"
                    " ---\n"
                )
                raw_txt: str = occ["raw_excerpt"]
                matched_t: str = occ.get("matched_term") or candidate
                if matched_t and matched_t not in terms_to_highlight:
                    terms_to_highlight.append(matched_t)
                replaced_txt: str = occ.get("anon_excerpt") or raw_txt.replace(
                    matched_t, proposed_alias
                )
                self.txt_before.insert("end", header + raw_txt + "\n\n")
                self.txt_after.insert("end", header + replaced_txt + "\n\n")
            for term in terms_to_highlight:
                self._highlight_term(self.txt_before, term, "hit")
            self._highlight_term(self.txt_after, proposed_alias, "rep")
        self.txt_before.configure(state="disabled")
        self.txt_after.configure(state="disabled")

    def _build_footer(
        self,
        on_approve: Optional[Callable[[], None]],
        on_exclude: Optional[Callable[[], None]],
    ) -> None:
        """Construit la barre inférieure de boutons d'action."""
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="secondary"
        ).pack(side="right")
        if on_exclude is not None:
            make_styled_button(
                footer,
                text="Ignorer (c'est un faux positif)",
                command=self._handle_exclude,
                variant="secondary",
            ).pack(side="left", padx=(0, 8))
        if on_approve is not None:
            make_styled_button(
                footer,
                text="Masquer ce nom",
                command=self._handle_approve,
                variant="primary",
            ).pack(side="left")

    @staticmethod
    def _highlight_term(widget: tk.Text, term: str, tag: str) -> None:
        """Surligne toutes les occurrences insensibles à la casse de term."""
        if not term:
            return
        start: str = "1.0"
        while True:
            pos: str = widget.search(term, start, stopindex="end", nocase=True)
            if not pos:
                break
            end_pos: str = f"{pos}+{len(term)}c"
            widget.tag_add(tag, pos, end_pos)
            start = end_pos

    def _handle_approve(self) -> None:
        """Ferme la modale et valide le masquage du candidat."""
        self.destroy()
        if self._on_approve is not None:
            self._on_approve()

    def _handle_exclude(self) -> None:
        """Ferme la modale et marque le candidat comme faux positif."""
        self.destroy()
        if self._on_exclude is not None:
            self._on_exclude()
