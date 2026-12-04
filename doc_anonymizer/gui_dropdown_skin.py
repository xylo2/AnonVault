# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Rendu antialiasé et calcul de rognage du texte pour CleanDropdown."""
import tkinter as tk
from tkinter import font as tkfont
from typing import Any, Dict, Tuple

_DROPDOWN_IMAGE_CACHE: Dict[Tuple[int, int, int, str, str, str], Any] = {}


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """Convertit une couleur hexadécimale #RRGGBB en tuple (R, G, B)."""
    h: str = hex_color.lstrip("#")
    if len(h) != 6:
        return (255, 255, 255)
    return (int(h[:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def render_rounded_dropdown_image(
    master: tk.Misc,
    width: int,
    height: int,
    border_hex: str,
    btn_bg_hex: str,
    card_bg_hex: str = "#ffffff",
) -> Any:
    """Génère et met en cache une tk.PhotoImage PPM à coins arrondis."""
    w: int = max(40, width)
    h: int = max(20, height)
    root_id: int = id(master.winfo_toplevel())
    cache_key = (root_id, w, h, border_hex, btn_bg_hex, card_bg_hex)
    cached = _DROPDOWN_IMAGE_CACHE.get(cache_key)
    if cached is not None:
        return cached
    bg_rgb = hex_to_rgb(card_bg_hex)
    bd_rgb = hex_to_rgb(border_hex)
    btn_rgb = hex_to_rgb(btn_bg_hex)
    in_rgb = (255, 255, 255)
    rad: float = 8.0
    bw: float = 1.2
    btn_start_x: float = float(w - 36)
    cx: float = (w - 1.0) / 2.0
    cy: float = (h - 1.0) / 2.0
    hx: float = cx - rad
    hy: float = cy - rad
    subs: Tuple[float, float] = (-0.25, 0.25)
    buf = bytearray(w * h * 3)
    idx: int = 0
    for y in range(h):
        for x in range(w):
            r_acc = g_acc = b_acc = 0
            for sy in subs:
                dy: float = max(0.0, abs((y + sy) - cy) - hy)
                for sx in subs:
                    px: float = x + sx
                    dx: float = max(0.0, abs(px - cx) - hx)
                    dist: float = (dx * dx + dy * dy) ** 0.5 - rad
                    c = (
                        bg_rgb
                        if dist > 0.0
                        else (bd_rgb if dist > -bw else (btn_rgb if px >= btn_start_x else in_rgb))
                    )
                    r_acc += c[0]
                    g_acc += c[1]
                    b_acc += c[2]
            buf[idx] = r_acc >> 2
            buf[idx + 1] = g_acc >> 2
            buf[idx + 2] = b_acc >> 2
            idx += 3
    ppm_header: bytes = f"P6\n{w} {h}\n255\n".encode("ascii")
    try:
        photo = tk.PhotoImage(
            master=master, data=ppm_header + bytes(buf), format="PPM"
        )
        _DROPDOWN_IMAGE_CACHE[cache_key] = photo
        return photo
    except tk.TclError:
        return None


def fit_dropdown_label(raw_text: str, avail_px: int, font_pt: int) -> str:
    """Rogne le libellé avec '…' pour ne jamais empiéter sur la flèche."""
    if avail_px <= 16 or not raw_text:
        return ""
    try:
        f_obj = tkfont.Font(family="Segoe UI", size=font_pt)
        if f_obj.measure(raw_text) <= avail_px:
            return raw_text
        trimmed: str = raw_text
        while len(trimmed) > 1 and f_obj.measure(trimmed + "…") > avail_px:
            trimmed = trimmed[:-1]
        return f"{trimmed}…"
    except tk.TclError:
        max_chars: int = max(4, avail_px // 7)
        return raw_text if len(raw_text) <= max_chars else f"{raw_text[:max_chars - 1]}…"
