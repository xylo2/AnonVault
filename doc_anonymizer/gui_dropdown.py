# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Sélecteur déroulant antialiasé avec rognage automatique avant la flèche."""
import tkinter as tk
from tkinter import ttk
from typing import Any, Callable, List, Optional
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_dropdown_skin import (
    fit_dropdown_label,
    render_rounded_dropdown_image,
)
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_widget_keyboard_accessible,
    register_scalable_font,
    scaled_size,
)


class CleanDropdown(tk.Canvas):
    """Sélecteur déroulant à coins arrondis antialiasés et rognage propre."""

    ARROW_ZONE_PX: int = 42

    def __init__(
        self, parent: tk.Misc, variable: tk.StringVar, values: List[str],
        width: int = 260, command: Optional[Callable[[str], Any]] = None,
    ) -> None:
        """Initialise le sélecteur déroulant avec largeur minimale adaptative."""
        self._box_w: int = max(110, width)
        self._box_h: int = max(34, int(round(34 * _gw.UI_FONT_SCALE)))
        parent_bg: str = UI_COLORS["card"]
        try:
            parent_bg = str(parent.cget("bg"))
        except tk.TclError:
            pass
        self._parent_bg: str = parent_bg
        super().__init__(
            parent, width=self._box_w, height=self._box_h, bg=parent_bg,
            highlightthickness=0, bd=0, cursor="hand2",
        )
        self.variable: tk.StringVar = variable
        self._values: List[str] = list(values) if values else []
        self._command: Optional[Callable[[str], Any]] = command
        self._popup: Optional[tk.Toplevel] = None
        self._hovered: bool = False
        self._bg_photo: Any = None
        self._text_id: int = self.create_text(
            10, self._box_h // 2, text="", anchor="w",
            fill=UI_COLORS["text"], font=("Segoe UI", scaled_size(9)),
        )
        self.variable.trace_add("write", lambda *_a: self._sync_text())
        self._redraw_skin()
        self.bind("<Configure>", lambda _e: self._redraw_skin())
        self.bind("<Button-1>", lambda _e: self._toggle_menu())
        self.bind("<Enter>", lambda _e: self._set_hover(True))
        self.bind("<Leave>", lambda _e: self._set_hover(False))
        self.bind("<FocusIn>", lambda _e: self._redraw_skin())
        self.bind("<FocusOut>", lambda _e: self._redraw_skin())
        make_widget_keyboard_accessible(self, command=self._toggle_menu)
        self.bind("<Down>", lambda _e: (self._open_menu(), "break"))
    def _current_width(self) -> int:
        """Retourne la largeur effective du widget en pixels."""
        w_real: int = self.winfo_width()
        return max(self._box_w, w_real) if w_real > 10 else self._box_w

    def _sync_text(self) -> None:
        """Met à jour le texte affiché en respectant la marge avant la flèche."""
        cur_w: int = self._current_width()
        fitted: str = fit_dropdown_label(
            self.variable.get(), cur_w - 10 - self.ARROW_ZONE_PX, scaled_size(9)
        )
        try:
            self.itemconfigure(
                self._text_id, text=fitted, font=("Segoe UI", scaled_size(9))
            )
        except tk.TclError:
            pass

    def _set_hover(self, state: bool) -> None:
        """Active ou désactive l'état de survol visuel."""
        self._hovered = state
        self._redraw_skin()

    def _redraw_skin(self) -> None:
        """Redessine le fond arrondi, la zone de flèche et le texte rogné."""
        target_h: int = max(34, int(round(34 * _gw.UI_FONT_SCALE)))
        if int(self.cget("height")) != target_h:
            self._box_h = target_h
            super().configure(height=target_h)
        cur_w: int = self._current_width()
        cur_h: int = target_h
        active: bool = self._popup is not None or self.focus_displayof() is self
        border_c: str = UI_COLORS["primary"] if active else UI_COLORS["border_strong"]
        btn_c: str = "#e2e8f0" if self._hovered else "#f1f5f9"
        photo = render_rounded_dropdown_image(
            self, cur_w, cur_h, border_c, btn_c, self._parent_bg
        )
        self.delete("skin")
        if photo is not None:
            self._bg_photo = photo
            self.create_image(0, 0, image=photo, anchor="nw", tags="skin")
        else:
            self.create_rectangle(
                1, 1, cur_w - 2, cur_h - 2, fill="#ffffff", outline=border_c, tags="skin"
            )
        self.create_text(
            cur_w - 18, cur_h // 2, text="▾", fill="#334155",
            font=("Segoe UI", scaled_size(11), "bold"), tags="skin",
        )
        self.coords(self._text_id, 10, cur_h // 2)
        self._sync_text()
        self.tag_raise(self._text_id)
    def _close_menu(self) -> None:
        """Ferme le menu déroulant flottant."""
        if self._popup is not None:
            try:
                self._popup.grab_release()
                self._popup.destroy()
            except tk.TclError:
                pass
            self._popup = None
            self._redraw_skin()

    def _toggle_menu(self) -> None:
        """Ouvre ou ferme le menu déroulant."""
        self._close_menu() if self._popup is not None else self._open_menu()

    def _open_menu(self) -> None:
        """Ouvre la liste déroulante avec barre de défilement si > 10 entrées."""
        if not self._values:
            return
        self._close_menu()
        self.update_idletasks()
        row_h: int = max(30, int(round(30 * _gw.UI_FONT_SCALE)))
        need_scroll: bool = len(self._values) > 10
        max_txt_w: int = max((len(v) * 8 + 32 for v in self._values), default=160)
        box_w: int = max(self.winfo_width(), min(420, max_txt_w)) + (16 if need_scroll else 0)
        box_h: int = min(len(self._values), 10) * row_h + 2
        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.wm_geometry(f"{box_w}x{box_h}+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height() + 2}")
        popup.configure(bg=UI_COLORS["border_strong"], padx=1, pady=1)
        canvas = tk.Canvas(popup, bg="#ffffff", highlightthickness=0, bd=0)
        inner = tk.Frame(canvas, bg="#ffffff")
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        if need_scroll:
            sb = ttk.Scrollbar(popup, orient="vertical", command=canvas.yview)
            canvas.configure(yscrollcommand=sb.set)
            sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        cur_val: str = self.variable.get()
        for val in self._values:
            is_cur: bool = val == cur_val
            item_lbl = tk.Label(
                inner, text=val, bg="#eff6ff" if is_cur else "#ffffff",
                fg="#1d4ed8" if is_cur else UI_COLORS["text"],
                font=("Segoe UI", scaled_size(9), "bold" if is_cur else "normal"),
                anchor="w", padx=12, pady=5, cursor="hand2",
            )
            item_lbl.pack(fill="x")
            item_lbl.bind("<Enter>", lambda _e, lbl=item_lbl: lbl.configure(bg="#eff6ff", fg="#1d4ed8"))
            item_lbl.bind("<Leave>", lambda _e, lbl=item_lbl, sel=is_cur: lbl.configure(bg="#eff6ff" if sel else "#ffffff", fg="#1d4ed8" if sel else UI_COLORS["text"]))
            item_lbl.bind("<Button-1>", lambda _e, v=val: self._choose(v))
        inner.update_idletasks()
        canvas.itemconfigure(win_id, width=max(120, box_w - (18 if need_scroll else 2)))
        canvas.configure(scrollregion=(0, 0, box_w, inner.winfo_reqheight()))
        if need_scroll:
            canvas.bind("<MouseWheel>", lambda e: canvas.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        self._popup = popup
        self._redraw_skin()
        popup.bind("<Escape>", lambda _e: self._close_menu())
        popup.bind("<Button-1>", lambda e: self._close_menu() if e.widget is popup else None)
        popup.focus_set()
        popup.grab_set()

    def _choose(self, value: str) -> None:
        """Applique la valeur sélectionnée et déclenche le callback."""
        self._close_menu()
        self.variable.set(value)
        if self._command is not None:
            self._command(value)

    def configure(self, **kwargs: Any) -> Any:  # type: ignore[override]
        """Met à jour dynamiquement les options ou la largeur du widget."""
        if "font" in kwargs:
            kwargs.pop("font")
        if "values" in kwargs:
            self._values = list(kwargs.pop("values") or [])
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if "width" in kwargs:
            self._box_w = max(110, int(kwargs["width"]))
        res = super().configure(**kwargs) if kwargs else None
        self._redraw_skin()
        return res

    def set(self, val: str) -> None:
        """Définit la valeur affichée."""
        self.variable.set(val)

    def get(self) -> str:
        """Retourne la valeur affichée."""
        return self.variable.get()


def make_modern_dropdown(
    parent: tk.Misc, variable: tk.StringVar, values: List[str],
    width: int = 260, command: Optional[Callable[[str], Any]] = None,
) -> Any:
    """Construit un sélecteur déroulant moderne ou un ttk.Combobox en mode lecteur d'écran."""
    if _gw.SCREEN_READER_MODE:
        cb_tk = ttk.Combobox(
            parent, textvariable=variable, values=values, state="readonly",
            width=max(14, width // 8), font=("Segoe UI", scaled_size(9)),
        )
        if command is not None:
            cb_tk.bind("<<ComboboxSelected>>", lambda _e: command(variable.get()))
        register_scalable_font(cb_tk, "Segoe UI", 9, "normal")
        make_widget_keyboard_accessible(cb_tk)
        return cb_tk
    cb = CleanDropdown(parent, variable, values, width=width, command=command)
    register_scalable_font(cb, "Segoe UI", 9, "normal")
    return cb
