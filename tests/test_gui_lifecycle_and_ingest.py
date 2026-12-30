# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires du cycle de vie de la fenêtre et de l'ingestion de pièces."""

import os
import shutil
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestGuiLifecycleAndIngest(unittest.TestCase):
    """Vérifie le cycle de vie fenêtre, le zoom, les recherches et l'ingestion."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_gui_life_")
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
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        try:
            self.app = acquire_shared_gui_app(self.tmp_root)
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_gate_validation_and_workspace_switching(self) -> None:
        """Vérifie le rejet d'un nom vide/invalide et l'ouverture d'un dossier existant."""
        with patch("doc_anonymizer.gui_gate_mixin.messagebox.showwarning") as m_warn:
            self.app.gate_action_var.set("create")
            self.app.gate_new_name_var.set("   ")
            self.app._confirm_gate_and_workspace()
            self.assertEqual(m_warn.call_count, 1)

        with patch("doc_anonymizer.gui_gate_mixin.messagebox.showerror") as m_err:
            self.app.gate_new_name_var.set("...")
            self.app._confirm_gate_and_workspace()
            self.assertEqual(m_err.call_count, 1)

        ini_a: str = self.app.controller.create_workspace("Affaire_A")
        ini_b: str = self.app.controller.create_workspace("Affaire_B")
        self.app._refresh_gate_workspace_panel()
        self.assertEqual(self.app.gate_action_var.get(), "open")
        self.app.gate_existing_var.set("Affaire_A")
        self.app._confirm_gate_and_workspace()
        self.assertEqual(
            os.path.abspath(self.app.current_ini_var.get()), os.path.abspath(ini_a)
        )
        self.assertNotEqual(os.path.abspath(ini_a), os.path.abspath(ini_b))

    def test_search_clear_focus_settings_prompt_and_close_guard(self) -> None:
        """Valide Échap (vidage recherche), Ctrl+F, recalcul après réglages et fermeture."""
        self.app.gate_new_name_var.set("Dossier_Lifecycle")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        self.app._show_page("setup")
        self.app.ent_contact_search.insert(0, "Camille")
        self.app._focus_contact_search()
        self.app._clear_active_search()
        self.assertEqual(self.app.ent_contact_search.get(), "")

        self.app._last_focus_refresh_ts = 0.0
        self.app._on_window_focus_in()
        with patch.object(self.app, "_refresh_contact_filter_list") as m_ref_focus:
            self.app._last_focus_refresh_ts = 0.0
            self.app._on_window_focus_in()
            m_ref_focus.assert_not_called()

        os.makedirs(os.path.join(paths["results_dir"], "batch_01"), exist_ok=True)
        with (
            patch(
                "doc_anonymizer.gui_window_lifecycle.messagebox.askyesno",
                return_value=True,
            ) as m_ask_set,
            patch.object(self.app, "_start_job") as mock_job,
        ):
            self.app._on_workspace_settings_saved(ini_p)
            self.assertEqual(m_ask_set.call_count, 1)
            self.assertEqual(mock_job.call_args[0], ("reset_anonymize_only",))

        self.app.is_running = True
        fake_proc = type("FakeProc", (), {"poll": staticmethod(lambda: None)})()
        self.app.current_proc = fake_proc
        with patch(
            "doc_anonymizer.gui_window_lifecycle.messagebox.askyesno",
            return_value=False,
        ) as m_ask_close:
            self.app._on_close_requested()
            self.assertEqual(m_ask_close.call_count, 1)
            self.assertFalse(self.app._closing)
        self.app.is_running = False
        self.app.current_proc = None

    def test_ingest_external_sources_and_open_folders(self) -> None:
        """Vérifie l'ingestion via dialogues, support externe et ouverture OS."""
        self.app.gate_new_name_var.set("Dossier_Ingest")
        self.app._confirm_gate_and_workspace()
        ext_f: str = os.path.join(self.tmp_root, "usb_piece.txt")
        with open(ext_f, "w", encoding="utf-8") as f_e:
            f_e.write("Contenu externe\n")

        with (
            patch(
                "doc_anonymizer.gui_ingest_mixin.filedialog.askopenfilenames",
                return_value=(ext_f,),
            ) as m_dlg,
            patch.object(self.app, "_trigger_silent_prewarm") as m_pre1,
        ):
            self.app._link_external_files()
            self.assertEqual(m_dlg.call_count, 1)
            self.assertEqual(m_pre1.call_count, 1)
        self.assertEqual(len(self.app.links_tree.get_children()), 1)

        with (
            patch.object(
                LinkedSourcesManager,
                "classify_storage_location",
                return_value=(True, "Support externe (E:)"),
            ),
            patch(
                "doc_anonymizer.gui_ingest_mixin.messagebox.askyesno", return_value=True
            ) as m_ask_ext,
            patch.object(self.app, "_trigger_silent_prewarm") as m_pre2,
        ):
            self.app._ingest_selected_paths([ext_f])
            self.assertEqual(m_ask_ext.call_count, 1)
            self.assertEqual(m_pre2.call_count, 1)
        self.assertIn("1 copie(s)", self.app.status_var.get())

        with patch.object(self.app, "_open_path_in_os") as mock_open:
            self.app._open_workspace_folder("sources_dir")
            self.app._open_sms_exports_folder()
            self.app._open_chat_exports_folder()
            self.assertEqual(mock_open.call_count, 3)
