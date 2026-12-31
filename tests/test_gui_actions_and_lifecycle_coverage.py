# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests rapides des garde-fous GUI (désanonymisation, audit, ingestion, lifecycle)."""

import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.gui_controller import AnonymizerGuiController
from tests.gui_test_helpers import HeadlessMixinsHost


class TestGuiActionsAndLifecycleCoverage(unittest.TestCase):
    """Vérifie les garde-fous et actions GUI sur contrôleur réel."""

    def test_deanon_and_ingest_guards_without_workspace(self) -> None:
        """Vérifie les alertes quand aucun dossier de travail n'est sélectionné."""
        h_empty = HeadlessMixinsHost("")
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

    def test_lawyer_pack_pdf_redaction_and_step_navigation(self) -> None:
        """Exerce le Pack Avocat, le caviardage PDF et la navigation sur dossier réel."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ctrl = AnonymizerGuiController(tmpdir)
            ini_p = ctrl.create_workspace("Dossier_Actions_Guard")
            h = HeadlessMixinsHost(ini_p, controller=ctrl)
            with patch(
                "doc_anonymizer.gui_audit_export_mixin.messagebox.showwarning"
            ) as m_law:
                h._export_lawyer_pack()
                self.assertEqual(m_law.call_count, 1)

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
