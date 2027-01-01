# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Boîte de dialogue d'attribution ou création de contact pour un numéro SMS."""

import tkinter as tk
from tkinter import messagebox
from typing import Any, Callable, Dict, List
from desktop_app_kit import (
    UI_COLORS,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class SmsContactAssignDialog(tk.Toplevel):
    """Permet d'associer un numéro SMS à un contact existant ou de le créer."""

    def __init__(
        self,
        parent: tk.Misc,
        phone: str,
        contacts: List[Dict[str, Any]],
        on_assign_existing: Callable[[Dict[str, Any]], None],
        on_create_new: Callable[[str], None],
    ) -> None:
        """Initialise la modale d'attribution de contact SMS."""
        super().__init__(parent)
        self.title(f"Associer le numéro {phone} à un contact")
        self.geometry("620x480")
        self.minsize(520, 400)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._contacts: List[Dict[str, Any]] = list(contacts)
        self._filtered: List[Dict[str, Any]] = list(contacts)
        self._on_assign_existing = on_assign_existing
        self._on_create_new = on_create_new
        self._build_ui(phone)
        self._refresh_list()
        self.bind("<Escape>", lambda _e: self.destroy())

    def _build_existing_box(self, body: tk.Frame) -> None:
        """Construit la carte de sélection d'un contact existant."""
        box_ex = tk.Frame(
            body,
            bg=UI_COLORS["card"],
            padx=12,
            pady=10,
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
        )
        box_ex.pack(fill="both", expand=True, pady=(0, 8))
        tk.Label(
            box_ex,
            text="1. Rattacher à un contact existant :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(9), "bold"),
        ).pack(anchor="w", pady=(0, 4))
        self.search_var = tk.StringVar()
        ent_s = make_modern_entry(
            box_ex, self.search_var, width=260, placeholder="Rechercher un contact..."
        )
        ent_s.pack(fill="x", pady=(0, 6))
        self.search_var.trace_add("write", lambda *_a: self._refresh_list())
        self.listbox = tk.Listbox(
            box_ex, height=6, font=("Segoe UI", scaled_size(9)), exportselection=False
        )
        self.listbox.pack(fill="both", expand=True, pady=(0, 6))
        self.listbox.bind("<Double-1>", lambda _e: self._confirm_existing())
        make_styled_button(
            box_ex,
            text="Associer au contact sélectionné",
            command=self._confirm_existing,
            variant="primary",
        ).pack(anchor="e")

    def _build_create_box(self, body: tk.Frame) -> None:
        """Construit la carte de création d'un nouveau contact."""
        box_nw = tk.Frame(
            body,
            bg=UI_COLORS["card"],
            padx=12,
            pady=10,
            highlightbackground=UI_COLORS["border"],
            highlightthickness=1,
        )
        box_nw.pack(fill="x")
        tk.Label(
            box_nw,
            text="2. Ou créer un nouveau contact :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(9), "bold"),
        ).pack(anchor="w", pady=(0, 4))
        row_nw = tk.Frame(box_nw, bg=UI_COLORS["card"])
        row_nw.pack(fill="x")
        self.new_name_var = tk.StringVar()
        ent_n = make_modern_entry(
            row_nw, self.new_name_var, width=240, placeholder="Ex. Camille Dupont"
        )
        ent_n.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ent_n.bind("<Return>", lambda _e: self._confirm_new())
        make_styled_button(
            row_nw,
            text="Créer et associer",
            command=self._confirm_new,
            variant="success",
        ).pack(side="right")

    def _build_ui(self, phone: str) -> None:
        """Construit les zones de recherche, de sélection et de création."""
        hdr = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=16, pady=10)
        hdr.pack(fill="x")
        lbl_h = tk.Label(
            hdr,
            text=f"Numéro SMS : {phone}",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        lbl_h.pack(anchor="w")
        register_scalable_font(lbl_h, "Segoe UI", 11, "bold")
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=10)
        body.pack(fill="both", expand=True)
        self._build_existing_box(body)
        self._build_create_box(body)
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=14, pady=8)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Annuler", command=self.destroy, variant="secondary"
        ).pack(side="right")

    def _refresh_list(self) -> None:
        """Filtre la liste des contacts selon la saisie."""
        q: str = self.search_var.get().strip().lower()
        self.listbox.delete(0, "end")
        self._filtered = []
        for it in self._contacts:
            disp: str = str(it.get("display_name") or "").strip()
            ids_txt: str = ", ".join(str(x) for x in it.get("identifiers", []))
            if not q or q in f"{disp} {ids_txt}".lower():
                self._filtered.append(it)
                suffix: str = f" ({ids_txt})" if ids_txt else ""
                self.listbox.insert("end", f"{disp}{suffix}")

    def _confirm_existing(self) -> None:
        """Valide le rattachement au contact sélectionné."""
        sel = self.listbox.curselection()
        if not sel:
            messagebox.showwarning(
                "Sélection requise", "Choisissez un contact dans la liste.", parent=self
            )
            return
        chosen = self._filtered[int(next(iter(sel)))]
        self.destroy()
        self._on_assign_existing(chosen)

    def _confirm_new(self) -> None:
        """Valide la création d'un nouveau contact pour ce numéro."""
        name: str = self.new_name_var.get().strip()
        if not name:
            messagebox.showwarning(
                "Nom requis", "Saisissez le nom du nouveau contact.", parent=self
            )
            return
        self.destroy()
        self._on_create_new(name)
