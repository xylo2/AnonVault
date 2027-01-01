# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Modale d'aperçu des premiers et derniers messages SMS d'un correspondant."""

import tkinter as tk
from tkinter import ttk
from typing import Callable, Dict, List, Optional
from desktop_app_kit import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.gui_table_utils import bind_responsive_wraplength


class SmsConversationPreviewDialog(tk.Toplevel):
    """Fenêtre modale affichant un extrait chronologique d'une conversation SMS."""

    def __init__(
        self,
        parent: tk.Misc,
        phone: str,
        display_name: str,
        preview_data: Dict[str, object],
        on_keep: Optional[Callable[[], None]] = None,
        on_exclude: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initialise la modale d'aperçu SMS et ses actions rapides."""
        super().__init__(parent)
        self.title(f"Aperçu des SMS — {display_name} ({phone})")
        self.geometry("820x540")
        self.minsize(640, 420)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._on_keep = on_keep
        self._on_exclude = on_exclude

        total_cnt: int = int(preview_data.get("total") or 0)
        self._build_header(phone, display_name, total_cnt)
        self._build_body(preview_data)
        self._build_footer()
        self.bind("<Escape>", lambda _e: self.destroy())
        self.bind("<Return>", lambda _e: self._handle_keep())

    def _build_header(self, phone: str, display_name: str, total_cnt: int) -> None:
        """Construit le bandeau supérieur avec retour à la ligne dynamique."""
        top = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=18, pady=12)
        top.pack(fill="x")
        self.lbl_header_title = tk.Label(
            top,
            text=f"Correspondant : {display_name}   •   Numéro : {phone}",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(10), "bold"),
            justify="left",
            anchor="w",
            wraplength=760,
        )
        self.lbl_header_title.pack(anchor="w", fill="x")
        register_scalable_font(self.lbl_header_title, "Segoe UI", 10, "bold")
        bind_responsive_wraplength(
            top,
            self.lbl_header_title,
            padding=36,
            min_width=320,
            min_container_width=80,
        )
        lbl_sub = tk.Label(
            top,
            text=f"{total_cnt} message(s) trouvé(s) dans les exports SMS (.xml).",
            bg=UI_COLORS["sidebar"],
            fg="#94a3b8",
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))
        register_scalable_font(lbl_sub, "Segoe UI", 8, "normal")

    def _build_body(self, preview_data: Dict[str, object]) -> None:
        """Remplit la zone de lecture avec barre de défilement verticale."""
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=12)
        body.pack(fill="both", expand=True)
        self.txt_preview = tk.Text(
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
        self.scroll_preview = ttk.Scrollbar(
            body, orient="vertical", command=self.txt_preview.yview
        )
        self.txt_preview.configure(yscrollcommand=self.scroll_preview.set)
        self.txt_preview.pack(side="left", fill="both", expand=True)
        self.scroll_preview.pack(side="right", fill="y")
        register_scalable_font(self.txt_preview, "Segoe UI", 9, "normal")
        self.txt_preview.tag_configure(
            "section", foreground="#1d4ed8", font=("Segoe UI", scaled_size(9), "bold")
        )
        self.txt_preview.tag_configure(
            "meta_in", foreground="#047857", font=("Segoe UI", scaled_size(8), "bold")
        )
        self.txt_preview.tag_configure(
            "meta_out", foreground="#6d28d9", font=("Segoe UI", scaled_size(8), "bold")
        )
        raw_first = preview_data.get("first")
        raw_last = preview_data.get("last")
        first_msgs: List[Dict[str, str]] = (
            list(raw_first) if isinstance(raw_first, list) else []
        )
        last_msgs: List[Dict[str, str]] = (
            list(raw_last) if isinstance(raw_last, list) else []
        )
        if not first_msgs:
            self.txt_preview.insert("1.0", "Aucun message texte trouvé pour ce numéro.")
        else:
            self._insert_section("=== PREMIERS MESSAGES ÉCHANGÉS ===", first_msgs)
            if last_msgs:
                self.txt_preview.insert("end", "\n")
                self._insert_section("=== DERNIERS MESSAGES ÉCHANGÉS ===", last_msgs)
        self.txt_preview.configure(state="disabled")

    def _insert_section(self, title: str, messages: List[Dict[str, str]]) -> None:
        """Insère une section horodatée de messages dans le widget texte."""
        self.txt_preview.insert("end", title + "\n\n", ("section",))
        for msg in messages:
            direction: str = msg.get("direction", "Reçu")
            tag: str = "meta_out" if direction == "Envoyé" else "meta_in"
            header_ln: str = f"[{msg.get('date', '')}] {direction} :\n"
            self.txt_preview.insert("end", header_ln, (tag,))
            self.txt_preview.insert("end", f"{msg.get('body', '')}\n\n")

    def _build_footer(self) -> None:
        """Construit la barre inférieure avec les boutons Garder et Exclure."""
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="secondary"
        ).pack(side="right")
        if self._on_exclude is not None:
            make_styled_button(
                footer,
                text="✕ Exclure",
                command=self._handle_exclude,
                variant="danger_soft",
            ).pack(side="left", padx=(0, 8))
        if self._on_keep is not None:
            make_styled_button(
                footer, text="✓ Garder", command=self._handle_keep, variant="primary"
            ).pack(side="left")

    def _handle_keep(self) -> None:
        """Conserve le numéro et ferme la fenêtre d'aperçu."""
        self.destroy()
        if self._on_keep is not None:
            self._on_keep()

    def _handle_exclude(self) -> None:
        """Exclut le numéro et ferme la fenêtre d'aperçu."""
        self.destroy()
        if self._on_exclude is not None:
            self._on_exclude()
