# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests rapides des garde-fous GUI (désanonymisation, audit, ingestion, lifecycle)."""

import os
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.gui_audit_export_mixin import GuiAuditExportMixin
from doc_anonymizer.gui_deanon_actions_mixin import GuiDeanonActionsMixin
from doc_anonymizer.gui_ingest_mixin import GuiIngestMixin
from doc_anonymizer.gui_window_lifecycle import GuiWindowLifecycleMixin


class _FastGuiHarness(
    GuiAuditExportMixin,
    GuiDeanonActionsMixin,
    GuiIngestMixin,
    GuiWindowLifecycleMixin,
):
    """Harnais ultra-léger sans fenêtre Tcl/Tk pour tester les mixins GUI en < 10 ms."""

    def __init__(self, ini_path: str = "") -> None:
        self._closing = False
        self.is_running = False
        self.current_proc = None
        self.active_page_key = "setup"
        self.current_ini_var = SimpleNamespace(
            get=lambda: ini_path, set=lambda _v: None
        )  # type: ignore[assignment]
        self.status_var = SimpleNamespace(
            get=lambda: "", set=lambda v: setattr(self, "_last_status", v)
        )  # type: ignore[assignment]
        self._last_status = ""
        self.workflow_mode = "ia"
        self.deanon_files: list[str] = []
        self.deanon_proposals: list[dict] = []
        self.deanon_files_var = SimpleNamespace(set=lambda _v: None)
        self.deanon_edit_val_var = SimpleNamespace(get=lambda: "", set=lambda _v: None)
        self.audit_alias_edit_var = SimpleNamespace(get=lambda: "", set=lambda _v: None)
        self.audit_count_var = SimpleNamespace(set=lambda _v: None)
        self.lawyer_filter_mode_var = SimpleNamespace(get=lambda: "ai_list")
        self.txt_ai_pieces_list = SimpleNamespace(get=lambda *_a: "aucune.txt")
        self.nav_buttons = {
            "gate": None,
            "documents": None,
            "duplicates": None,
            "setup": None,
            "sms": None,
        }
        self.controller = MagicMock()
        self.shown_pages: list[str] = []

    def _show_page(self, key: str) -> None:
        self.active_page_key = key
        self.shown_pages.append(key)


class TestGuiActionsAndLifecycleCoverage(unittest.TestCase):
    """Vérifie les garde-fous et actions GUI sans surcoût graphique."""

    def test_deanon_audit_ingest_and_lifecycle_fast(self) -> None:
        """Exerce les garde-fous sans dossier, le Pack Avocat et la navigation."""
        h_empty = _FastGuiHarness("")
        with patch(
            "doc_anonymizer.gui_deanon_actions_mixin.messagebox.showwarning"
        ) as m_w1:
            h_empty._select_deanon_files()
            h_empty._open_ai_followup_dialog()
            self.assertEqual(m_w1.call_count, 2)
        with patch("doc_anonymizer.gui_ingest_mixin.messagebox.showwarning") as m_w2:
            h_empty._link_external_files()
            h_empty._link_external_folder()
            self.assertEqual(m_w2.call_count, 2)

        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[paths]\n")
            h = _FastGuiHarness(ini_p)
            h.controller.resolve_ai_selected_extracted_files.return_value = set()
            with patch(
                "doc_anonymizer.gui_audit_export_mixin.messagebox.showwarning"
            ) as m_law:
                h._export_lawyer_pack()
                self.assertEqual(m_law.call_count, 1)

            h.controller.redact_workspace_pdfs.return_value = (0, 0, tmpdir)
            with patch(
                "doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"
            ) as m_pdf:
                h._redact_workspace_pdfs_ui()
                self.assertEqual(m_pdf.call_count, 1)

            h.active_page_key = "duplicates"
            h._step_page(1)
            self.assertEqual(h.active_page_key, "setup")
            h._step_page(1)
            self.assertEqual(h.active_page_key, "sms")


if __name__ == "__main__":
    unittest.main()
