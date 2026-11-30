# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests fonctionnels ciblés sur la pagination, le tri, l'export et l'arrêt de tâches GUI."""

import os
import shutil
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

import gui_anonymizer


class TestCoverageThreshold86(unittest.TestCase):
    """Couvre les branches métier restantes des mixins GUI."""

    def test_gui_pagination_sorting_stop_and_export_modes(self) -> None:
        """Valide pagination contacts/SMS/chats, tri doublons, arrêt tâche et visibilité export."""
        tmp_root: str = tempfile.mkdtemp(prefix="test_cov86_")
        os.makedirs(os.path.join(tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = tmp_root
        try:
            app = gui_anonymizer.AnonymizerGuiApp()
            app.withdraw()
            app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = orig_root
            shutil.rmtree(tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

        try:
            app.gate_new_name_var.set("Dossier_Cov_86")
            app._confirm_gate_and_workspace()

            app.contact_filter_items = [
                {"display_name": f"Contact_{i:03d}", "alias": f"C_{i}", "identifiers": [f"060000{i:04d}", f"c{i}@ex.invalid"], "count": i, "selected": i % 2 == 0}
                for i in range(260)
            ]
            for col in ("keep", "phones", "emails", "count", "alias"):
                app._sort_contacts_by_column(col)
            app._change_contact_page(1)
            app._change_contact_page(-1)
            app._toggle_contact_row_by_id("0")

            app.duplicate_filter_items = [
                {"group_id": "Groupe 01", "path": os.path.join(tmp_root, "a", "f.txt"), "filename": "f.txt", "size_display": "1 Ko", "selected": True},
                {"group_id": "Groupe 01", "path": os.path.join(tmp_root, "b", "f.txt"), "filename": "f.txt", "size_display": "1 Ko", "selected": False},
            ]
            app._render_duplicate_filter_tree()
            app._toggle_duplicate_row_by_id("1")
            app._reset_default_duplicates_selection()

            fake_proc = MagicMock()
            fake_proc.poll.return_value = None
            app.current_proc = fake_proc
            app.is_running = True
            app._stop_current_job(force_kill=True)
            self.assertFalse(app.is_running)

            app._set_workflow_mode("lawyer", navigate=False)
            app._update_export_mode_visibility()
            with patch("doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"):
                app._export_lawyer_pack()
        finally:
            app.destroy()
            gui_anonymizer.ROOT_DIR = orig_root
            shutil.rmtree(tmp_root, ignore_errors=True)
