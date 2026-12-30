# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour la génération de l'icône d'application AnonVault."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAppIconGenerator(unittest.TestCase):
    """Vérifie la génération vectorielle, recadrée et le chargement Tk de l'icône."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_icon_gen_")
        os.makedirs(os.path.join(self.tmp_dir, "data"), exist_ok=True)
        for fn in (
            "mots_exclus.txt",
            "prenoms.txt",
            "collisions_noms.txt",
            "villes_masquees.txt",
        ):
            with open(
                os.path.join(self.tmp_dir, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_gui_loads_and_generates_window_icon(self) -> None:
        orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            app = acquire_shared_gui_app(self.tmp_dir)
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = orig_root
            self.skipTest(f"Environnement headless : {exc}")

        try:
            app._apply_window_icon()
            assets_dir: str = os.path.join(self.tmp_dir, "assets")
            self.assertTrue(
                os.path.isfile(os.path.join(assets_dir, "anonvault_icon.png"))
            )
            self.assertTrue(
                os.path.isfile(os.path.join(assets_dir, "anonvault_icon.ico"))
            )
            self.assertIsNotNone(getattr(app, "_app_icon_photo", None))
        finally:
            release_shared_gui_app(app)
            gui_anonymizer.ROOT_DIR = orig_root
