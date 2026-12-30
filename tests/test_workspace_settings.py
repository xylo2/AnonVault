# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.gui_widgets import set_ui_font_scale
from doc_anonymizer.workspace_settings_dialog import (
    WorkspaceSettingsDialog,
    WorkspaceSettingsManager,
)
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestWorkspaceSettings(unittest.TestCase):
    """Vérifie la persistance et la géométrie de WorkspaceSettingsDialog."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_ws_settings_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        set_ui_font_scale(1.0)
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_load_and_save_workspace_settings(self) -> None:
        ini_path: str = self.ctrl.create_workspace("Dossier_Parametres")
        defaults = WorkspaceSettingsManager.load_settings(ini_path)
        self.assertTrue(defaults["enable_ocr"])
        self.assertEqual(defaults["whisper_model"], "base")
        WorkspaceSettingsManager.save_settings(
            ini_path,
            {
                "masked_birth_dates": "14/07/1985, 02/05/2013",
                "extra_locations": "Ville-Alpha, Bourg-Beta",
                "numbered_placeholders": True,
                "whisper_model": "small",
            },
        )
        cfg = PipelineConfig(ini_path)
        self.assertEqual(cfg.masked_birth_dates, ["14/07/1985", "02/05/2013"])
        self.assertTrue(cfg.numbered_placeholders)
        self.assertEqual(cfg.whisper_model, "small")

    def test_dialog_geometry_scales_with_zoom(self) -> None:
        ini_path: str = self.ctrl.create_workspace("Dossier_Zoom_Parametres")
        try:
            root = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            self.skipTest(f"Environnement headless : {exc}")
        try:
            set_ui_font_scale(1.2)
            dlg = WorkspaceSettingsDialog(root, ini_path)
            w_val, h_val = dlg.initial_size
            self.assertGreaterEqual(w_val, 760)
            self.assertGreaterEqual(h_val, 660)
            self.assertEqual(dlg.minsize(), (640, 540))
            dlg.destroy()
        finally:
            release_shared_gui_app(root)
