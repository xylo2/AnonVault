# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Façade compatible vers desktop_app_kit pour les widgets et le zoom."""

import tkinter as tk
from typing import Any, Callable, List
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DesktopAppKit")

import desktop_app_kit.theme as _dak_theme  # noqa: E402
from desktop_app_kit import (  # noqa: E402, F401
    AccessibleTooltip,
    BUTTON_STYLES,
    CleanDropdown,
    CleanSegmentedTabs,
    HAS_CTK,
    LabeledModernEntry,
    SCREEN_READER_MODE,
    ScrollablePageContainer,
    UI_COLORS,
    UI_FONT_SCALE,
    configure_ttk_styles,
    ctk,
    load_saved_ui_font_scale as _kit_load_scale,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_stat_tile,
    make_styled_button as _kit_make_styled_button,
    make_widget_keyboard_accessible,
    register_scalable_font,
    save_ui_font_scale,
    scaled_size,
    set_button_enabled_style,
    set_screen_reader_mode as _kit_set_sr,
    set_ui_font_scale as _kit_set_scale,
)


def bind_responsive_wraplength(
    container: tk.Misc,
    label: tk.Label,
    padding: int = 56,
    min_width: int = 320,
    min_container_width: int = 120,
    add: str = "",
) -> None:
    """Ajuste wraplength uniquement sur changement réel de largeur (anti-boucle X11)."""
    state: List[int] = [0, 0, 0]

    def _on_cfg(event: Any) -> None:
        """Met à jour wraplength lors d'un redimensionnement horizontal significatif."""
        width: int = int(getattr(event, "width", 0) or 0)
        if width <= min_container_width or abs(width - state[0]) < 8:
            return
        state[0] = width
        if state[2] >= 6:
            return
        target_w: int = max(min_width, width - padding)
        if abs(target_w - state[1]) >= 8:
            state[1] = target_w
            state[2] += 1
            label.configure(wraplength=target_w)

    if add:
        container.bind("<Configure>", _on_cfg, add=add)
    else:
        container.bind("<Configure>", _on_cfg)


def make_styled_button(
    parent: Any,
    text: str,
    command: Callable[[], Any],
    variant: str = "primary",
    tooltip: str = "",
    height: int = 34,
) -> Any:
    """Délègue à DesktopAppKit en exposant cget('disabledforeground') sur CTkButton."""
    btn: Any = _kit_make_styled_button(
        parent,
        text=text,
        command=command,
        variant=variant,
        tooltip=tooltip,
        height=height,
    )
    if HAS_CTK and ctk is not None and isinstance(btn, ctk.CTkButton):
        orig_cget = btn.cget

        def _compat_cget(attr_name: str) -> Any:
            """Retourne text_color lorsque disabledforeground est interrogé."""
            if attr_name == "disabledforeground":
                return orig_cget("text_color")
            return orig_cget(attr_name)

        btn.cget = _compat_cget  # type: ignore[method-assign]
    return btn


def set_screen_reader_mode(enabled: bool) -> bool:
    """Synchronise SCREEN_READER_MODE entre AnonVault et DesktopAppKit."""
    global SCREEN_READER_MODE
    SCREEN_READER_MODE = _kit_set_sr(enabled)
    return SCREEN_READER_MODE


def load_saved_ui_font_scale(prefs_path: str) -> float:
    """Charge le facteur de zoom et synchronise UI_FONT_SCALE."""
    global UI_FONT_SCALE
    UI_FONT_SCALE = _kit_load_scale(prefs_path)
    return UI_FONT_SCALE


def set_ui_font_scale(new_scale: float, prefs_path: str = "") -> float:
    """Applique le zoom sur DesktopAppKit et met à jour UI_FONT_SCALE."""
    global UI_FONT_SCALE
    UI_FONT_SCALE = _kit_set_scale(new_scale, prefs_path=prefs_path)
    _dak_theme.UI_FONT_SCALE = UI_FONT_SCALE
    return UI_FONT_SCALE
