# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Modale d'aperçu détaillé d'un contact et de ses sources (Étape 2)."""

import os
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, Dict, List, Optional
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def build_contact_preview_lines(
    item: Dict[str, Any], source_files: Optional[List[str]] = None
) -> List[str]:
    """Construit la fiche détaillée d'un contact et de ses sources."""
    name: str = str(item.get("display_name") or item.get("alias") or "Contact").strip()
    alias: str = str(item.get("alias") or "").strip()
    source_lbl: str = str(item.get("source") or "Carnet").strip()
    decision: str = str(item.get("decision") or "undecided").strip()
    status_map: Dict[str, str] = {
        "keep": "✓ Gardé (anonymisé dans le dossier)",
        "ignore": "✕ Mis de côté (non anonymisé)",
        "undecided": "⏳ À trier",
    }
    idents: List[str] = [
        str(x).strip() for x in item.get("identifiers", []) if str(x).strip()
    ]
    phones, emails = TreeviewTableHelper.split_contact_identifiers(idents)
    domains: List[str] = TreeviewTableHelper.extract_contact_domains(idents)
    msg_count: int = int(item.get("message_count", item.get("count", 0)) or 0)
    n_ph: int = len(phones.split("•")) if phones else 0
    n_em: int = len(emails.split("•")) if emails else 0
    lines: List[str] = [
        f"Identité / Libellé : {name}",
        f"Alias d'anonymisation : {alias or '(généré automatiquement)'}",
        f"Statut actuel : {status_map.get(decision, decision)}",
        f"Origine : {source_lbl}",
        f"Volume d'échanges détecté : {msg_count} message(s)",
        "",
        f"Téléphones ({n_ph}) : {phones or 'Aucun'}",
        f"E-mails ({n_em}) : {emails or 'Aucun'}",
        f"Domaines : {', '.join(domains) if domains else 'Aucun domaine'}",
    ]
    src_list: List[str] = [
        str(s).strip()
        for s in (source_files or item.get("source_files") or [])
        if str(s).strip()
    ]
    if src_list:
        lines.extend(["", "Fichiers sources associés :"])
        for fp in src_list[:15]:
            lines.append(f"  • {os.path.basename(fp)}  ({fp})")
    return lines


class ContactSourcePreviewDialog(tk.Toplevel):
    """Modale affichant les coordonnées, sources et actions rapides d'un contact."""

    def __init__(
        self,
        parent: tk.Misc,
        item: Dict[str, Any],
        source_files: Optional[List[str]] = None,
        on_decision: Optional[Callable[[str], None]] = None,
    ) -> None:
        """Initialise la modale d'aperçu contact/source."""
        super().__init__(parent)
        self._on_decision = on_decision
        title_name: str = str(
            item.get("display_name") or item.get("alias") or "Contact"
        ).strip()
        self.title(f"Aperçu du contact & des sources — {title_name}")
        self.geometry("720x460")
        self.minsize(560, 360)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        lines: List[str] = build_contact_preview_lines(item, source_files)
        self._build_header_and_body(title_name, lines)
        self._build_footer()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _apply_and_close(self, decision: str) -> None:
        """Applique la décision choisie puis ferme la modale."""
        if callable(self._on_decision):
            self._on_decision(decision)
        self.destroy()

    def _build_header_and_body(self, title_name: str, lines: List[str]) -> None:
        """Construit l'en-tête et la zone de texte détaillée."""
        top = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=16, pady=10)
        top.pack(fill="x")
        lbl_t = tk.Label(
            top,
            text=f"Fiche contact : {title_name}",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(10), "bold"),
            anchor="w",
        )
        lbl_t.pack(anchor="w")
        register_scalable_font(lbl_t, "Segoe UI", 10, "bold")
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=12)
        body.pack(fill="both", expand=True)
        txt = tk.Text(
            body,
            wrap="word",
            font=("Segoe UI", scaled_size(9)),
            bg="#ffffff",
            fg=UI_COLORS["text"],
            relief="solid",
            bd=1,
            padx=12,
            pady=10,
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        register_scalable_font(txt, "Segoe UI", 9, "normal")
        txt.insert("1.0", "\n".join(lines))
        txt.configure(state="disabled")

    def _build_footer(self) -> None:
        """Construit les boutons d'action en pied de modale."""
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=10)
        footer.pack(fill="x")
        if callable(self._on_decision):
            for lbl, dec, var in (
                ("✓ Garder", "keep", "primary"),
                ("✕ Écarter", "ignore", "danger_soft"),
                ("↺ À trier", "undecided", "secondary"),
            ):
                make_styled_button(
                    footer,
                    text=lbl,
                    command=lambda d=dec: self._apply_and_close(d),
                    variant=var,
                ).pack(side="left", padx=(0, 6))
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="secondary"
        ).pack(side="right")
