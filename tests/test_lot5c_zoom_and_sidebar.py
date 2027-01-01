# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires Lot 5C : paliers de zoom 80-130 % et menu latéral rétractable."""

import os
import tempfile
import tkinter as tk
import unittest
from desktop_app_kit import (
    load_saved_ui_font_scale,
    set_ui_font_scale,
    theme as _dak_theme,
)
from doc_anonymizer.gui_shell_builder import (
    build_app_shell,
    compute_sidebar_width,
)
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin


class _DummyShellWindow(tk.Tk, GuiWindowLifecycleMixin):
    """Fenêtre minimale embarquant la coque graphique et le cycle de vie."""

    def __init__(self, prefs_file: str) -> None:
        super().__init__()
        self.withdraw()
        self._ui_prefs_file = prefs_file
        self.status_var = tk.StringVar(value="")
        build_app_shell(self)

    def _open_workspace_settings_dialog(self) -> None:
        """Stub neutre pour le bouton paramètres."""

    def _toggle_screen_reader_mode(self) -> None:
        """Stub neutre pour le bouton lecteur d'écran."""

    def _build_status_bars_and_pages(self, content_area: tk.Frame) -> None:
        """Construit une zone de contenu minimale pour tester la géométrie."""
        self.page_scroller = tk.Frame(content_area)
        self.page_scroller.pack(fill="both", expand=True)
class TestLot5cZoomAndSidebar(unittest.TestCase):
    """Vérifie le calibrage exact du zoom et le repli du menu latéral."""

    def setUp(self) -> None:
        self._orig_scale: float = _dak_theme.UI_FONT_SCALE
        self._tmp_dir = tempfile.TemporaryDirectory()
        self._prefs_path = os.path.join(self._tmp_dir.name, ".ui_preferences.json")
        try:
            self.app = _DummyShellWindow(self._prefs_path)
        except tk.TclError as exc:
            self._tmp_dir.cleanup()
            self.skipTest(f"Tkinter indisponible : {exc}")

    def tearDown(self) -> None:
        _dak_theme.UI_FONT_SCALE = self._orig_scale
        if hasattr(self, "app"):
            try:
                self.app.destroy()
            except tk.TclError:
                pass
        self._tmp_dir.cleanup()

    def test_zoom_steps_80_to_130_and_exact_100_return(self) -> None:
        """Vérifie les paliers 80 % -> 130 % par pas de 10 % et le retour à 100 %."""
        self.app._reset_font_scale()
        self.assertEqual(self.app.btn_zoom_reset.cget("text"), "100 %")
        self.app._adjust_font_scale(-0.1)
        self.app._adjust_font_scale(-0.1)
        self.app._adjust_font_scale(-0.1)
        self.assertAlmostEqual(_dak_theme.UI_FONT_SCALE, 0.80, places=2)
        self.assertEqual(self.app.btn_zoom_reset.cget("text"), "80 %")
        self.assertAlmostEqual(
            load_saved_ui_font_scale(self._prefs_path), 0.80, places=2
        )
        for expected_pct in ("90 %", "100 %", "110 %", "120 %", "130 %"):
            self.app._adjust_font_scale(0.1)
            self.assertEqual(self.app.btn_zoom_reset.cget("text"), expected_pct)
        self.app._adjust_font_scale(0.1)
        self.assertAlmostEqual(_dak_theme.UI_FONT_SCALE, 1.30, places=2)
        self.assertGreater(
            compute_sidebar_width(1.30), compute_sidebar_width(1.0)
        )
        set_ui_font_scale(1.0, prefs_path=self._prefs_path)
        self.assertAlmostEqual(_dak_theme.UI_FONT_SCALE, 1.0, places=2)

    def test_adaptive_header_and_collapsible_sidebar(self) -> None:
        """Vérifie l'en-tête adaptatif et le bouton flèche ◀ / ▶ du menu latéral."""
        self.assertTrue(bool(self.app.header_frame.pack_propagate()))
        self.assertTrue(bool(self.app.sidebar.winfo_manager()))
        self.assertEqual(self.app.btn_toggle_sidebar.cget("text"), "◀")
        self.app._toggle_sidebar()
        self.assertFalse(bool(self.app.sidebar.winfo_manager()))
        self.assertEqual(self.app.btn_toggle_sidebar.cget("text"), "▶")
        self.app._toggle_sidebar()
        self.assertTrue(bool(self.app.sidebar.winfo_manager()))
        self.assertEqual(self.app.btn_toggle_sidebar.cget("text"), "◀")


if __name__ == "__main__":
    unittest.main()
