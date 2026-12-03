# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Conteneur principal avec barres de défilement masquées si inutiles."""
import tkinter as tk
from tkinter import ttk
from typing import Any


class ScrollablePageContainer(tk.Frame):
    """Conteneur défilant masquant automatiquement les barres superflues."""

    def __init__(
        self, parent: tk.Misc, bg_color: str, pad_x: int = 22, pad_y: int = 16
    ) -> None:
        """Initialise le canevas et les barres de défilement."""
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
        """Ajuste la zone défilante et affiche uniquement les barres nécessaires."""
        self.update_idletasks()
        cw: int = self.canvas.winfo_width()
        ch: int = self.canvas.winfo_height()
        req_w: int = self.inner.winfo_reqwidth()
        req_h: int = self.inner.winfo_reqheight()
        need_h: bool = cw > 1 and req_w > (cw + 2)
        need_v: bool = ch > 1 and req_h > (ch + 2)
        if need_v:
            self.v_scroll.grid(row=0, column=1, sticky="ns")
        else:
            self.v_scroll.grid_remove()
            self.canvas.yview_moveto(0.0)
        if need_h:
            self.h_scroll.grid(row=1, column=0, sticky="ew")
        else:
            self.h_scroll.grid_remove()
            self.canvas.xview_moveto(0.0)
        target_w: int = max(cw, req_w) if cw > 1 else req_w
        target_h: int = max(ch, req_h) if ch > 1 else req_h
        self.canvas.itemconfigure(self._win_id, width=target_w, height=target_h)
        self.canvas.configure(scrollregion=(0, 0, target_w, target_h))

    def _on_inner_configure(self, _event: Any = None) -> None:
        """Synchronise lors du redimensionnement du contenu."""
        self._sync_scroll_region()

    def _on_canvas_configure(self, _event: Any = None) -> None:
        """Synchronise lors du redimensionnement de la fenêtre."""
        self._sync_scroll_region()

    def _on_shift_wheel(self, event: Any) -> str:
        """Gère le défilement horizontal avec Maj + Molette."""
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
