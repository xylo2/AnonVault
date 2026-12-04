# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Conteneur principal épousant strictement la largeur de la fenêtre."""
import tkinter as tk
from tkinter import ttk
from typing import Any


class ScrollablePageContainer(tk.Frame):
    """Conteneur défilant verticalement sans jamais déborder horizontalement."""

    def __init__(
        self, parent: tk.Misc, bg_color: str, pad_x: int = 16, pad_y: int = 8
    ) -> None:
        """Initialise le canevas et l'ascenseur vertical adaptatif."""
        super().__init__(parent, bg=bg_color)
        self._bg: str = bg_color
        self.canvas = tk.Canvas(
            self, bg=bg_color, highlightthickness=0, bd=0,
        )
        self.v_scroll = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview
        )
        self.h_scroll = ttk.Scrollbar(
            self, orient="horizontal", command=self.canvas.xview
        )
        self.canvas.configure(
            yscrollcommand=self.v_scroll.set,
            xscrollcommand=self.h_scroll.set,
        )
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self.inner = tk.Frame(self.canvas, bg=bg_color, padx=pad_x, pady=pad_y)
        self._win_id: int = self.canvas.create_window(
            (0, 0), window=self.inner, anchor="nw"
        )
        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Shift-MouseWheel>", self._on_shift_wheel)
        self.inner.bind("<Shift-MouseWheel>", self._on_shift_wheel)

    def _sync_scroll_region(self) -> None:
        """Aligne la largeur interne sur le canevas et masque les barres inutiles."""
        self.update_idletasks()
        cw: int = self.canvas.winfo_width()
        ch: int = self.canvas.winfo_height()
        req_h: int = self.inner.winfo_reqheight()
        target_w: int = cw if cw > 1 else self.inner.winfo_reqwidth()
        target_h: int = max(ch, req_h) if ch > 1 else req_h
        self.canvas.itemconfigure(self._win_id, width=target_w, height=target_h)
        need_v: bool = ch > 1 and req_h > (ch + 2)
        if need_v:
            self.v_scroll.grid(row=0, column=1, sticky="ns")
        else:
            self.v_scroll.grid_remove()
            self.canvas.yview_moveto(0.0)
        self.h_scroll.grid_remove()
        self.canvas.xview_moveto(0.0)
        self.canvas.configure(scrollregion=(0, 0, target_w, target_h))

    def _on_inner_configure(self, _event: Any = None) -> None:
        """Synchronise lors du redimensionnement du contenu."""
        self._sync_scroll_region()

    def _on_canvas_configure(self, _event: Any = None) -> None:
        """Synchronise lors du redimensionnement de la fenêtre."""
        self._sync_scroll_region()

    def _on_shift_wheel(self, event: Any) -> str:
        """Gère le défilement horizontal avec Maj + Molette si actif."""
        if not self.h_scroll.winfo_ismapped():
            return "break"
        delta: int = -1 if getattr(event, "delta", 0) > 0 else 1
        self.canvas.xview_scroll(delta * 3, "units")
        return "break"

    def reset_scroll(self) -> None:
        """Remet le défilement en haut à gauche."""
        self._sync_scroll_region()
        self.canvas.xview_moveto(0.0)
        self.canvas.yview_moveto(0.0)
