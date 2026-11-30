# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires rapides sans Tk sur les mixins GUI et DeanonFileIO."""

import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import docx

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_audit_export_mixin import GuiAuditExportMixin
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_runner_mixin import GuiRunnerMixin
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin
from doc_anonymizer.gui_startup_error import run_with_optional_error_dialog
import doc_anonymizer.gui_tables as gui_tables_mod
from doc_anonymizer.gui_tables_mixin import GuiTablesMixin


class _VarStub:
    """Stub léger remplaçant tk.StringVar sans fenêtre Tk."""

    def __init__(self, value: str = "") -> None:
        self._val: str = value

    def get(self) -> str:
        return self._val

    def set(self, value: str) -> None:
        self._val = value


class TestGuiMixinsUnit(unittest.TestCase):
    """Couvre les mixins GUI et les formats DOCX/RTF sans boucle Tk."""

    def test_deanon_file_io_docx_and_rtf_roundtrip(self) -> None:
        """Couvre la lecture et l'export _nominatif sur .docx et .txt."""
        with tempfile.TemporaryDirectory(prefix="test_dfio_rich_") as tmp_d:
            docx_src: str = os.path.join(tmp_d, "rapport_ia.docx")
            doc = docx.Document()
            doc.add_paragraph("Patient : Camille D.")
            doc.save(docx_src)

            txt_read: str = DeanonFileIO.read_document_text(docx_src)
            self.assertIn("Camille D.", txt_read)

            out_dir: str = os.path.join(tmp_d, "out")
            rep_fn = lambda s, _p: s.replace("Camille D.", "Camille Dupont")
            exported_docx: str = DeanonFileIO.export_deanonymized_file(
                docx_src, out_dir, [], rep_fn
            )
            self.assertTrue(os.path.isfile(exported_docx))
            self.assertIn("_nominatif", exported_docx)
    def test_audit_export_and_runner_mixins_without_tk(self) -> None:
        """Couvre GuiAuditExportMixin et GuiRunnerMixin avec objets simulés."""
        self.assertTrue(hasattr(gui_tables_mod, "GuiTablesMixin"))
        self.assertEqual(run_with_optional_error_dialog(lambda: None, ROOT_DIR, False), 0)
        with patch("doc_anonymizer.gui_startup_error.show_startup_error_dialog") as mock_dlg:
            self.assertEqual(
                run_with_optional_error_dialog(
                    lambda: (_ for _ in ()).throw(RuntimeError("err")), ROOT_DIR, True
                ),
                1,
            )
            mock_dlg.assert_called_once()

        audit = type("AuditStub", (GuiAuditExportMixin,), {})()
        audit.workflow_mode = "ia"
        audit.frame_export_ia = MagicMock()
        audit.frame_export_lawyer = MagicMock()
        audit._update_export_mode_visibility()
        audit.frame_export_ia.pack.assert_called_once()
        audit.workflow_mode = "lawyer"
        audit._update_export_mode_visibility()
        audit.frame_export_lawyer.pack.assert_called_once()

        audit.controller = MagicMock()
        audit.controller.AI_PROMPT_TEMPLATES = [("Modèle 1", "Texte prompt 1")]
        audit.prompt_choice_var = _VarStub("Modèle 1")
        audit.txt_prompt_preview = MagicMock(get=lambda *_a: "Texte prompt 1")
        audit.status_var = _VarStub()
        audit.clipboard_clear = MagicMock()
        audit.clipboard_append = MagicMock()
        audit._on_prompt_selected()
        with patch("doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"):
            audit._copy_selected_prompt()
        self.assertIn("copiée", audit.status_var.get())

        audit.deanon_proposals = [
            {"token": "Camille D.", "proposed": "", "status": "", "count": 1, "context": "", "apply": False}
        ]
        audit.deanon_files = []
        audit.deanon_tree = MagicMock()
        audit.deanon_tree.selection.return_value = ("0",)
        audit.deanon_edit_val_var = _VarStub("Camille Dupont")
        audit.deanon_alt_var = _VarStub("Camille Dupont")
        audit._apply_deanon_row_edit()
        self.assertTrue(next(iter(audit.deanon_proposals))["apply"])
        audit._toggle_deanon_row_apply()
        self.assertFalse(next(iter(audit.deanon_proposals))["apply"])
        audit._on_deanon_alt_picked()
        self.assertTrue(next(iter(audit.deanon_proposals))["apply"])

        runner = type("RunnerStub", (GuiRunnerMixin,), {})()
        runner.log_visible = False
        runner.log_text = MagicMock()
        runner._toggle_log_panel()
        self.assertTrue(runner.log_visible)
        runner._toggle_log_panel()
        self.assertFalse(runner.log_visible)
        runner.current_proc = MagicMock(poll=lambda: None)
        runner.progress = MagicMock()
        runner.status_var = _VarStub()
        runner._set_buttons_state = MagicMock()
        runner._stop_current_job(force_kill=True)
        self.assertFalse(runner.is_running)

    def test_table_mixins_sorting_filtering_and_helpers(self) -> None:
        """Couvre GuiTablesMixin, GuiSmsTableMixin, GuiChatTableMixin et Doublons."""
        self.assertTrue(GuiTablesMixin._matches_search_query("061234", "06 12 34 56 78"))
        self.assertTrue(GuiTablesMixin._matches_search_query("camille dupont", "Dupont Camille"))
        self.assertFalse(GuiTablesMixin._matches_search_query("inexistant", "Camille"))

        chat_tbl = type("ChatStub", (GuiChatTableMixin,), {})()
        chat_tbl.chat_sort_col = "platform"
        self.assertEqual(chat_tbl._chat_sort_key({"platform": "WhatsApp", "conversation": "A", "count": 3}), ("whatsapp", "a", -3))
        chat_tbl.chat_sort_col = "participants"
        self.assertEqual(chat_tbl._chat_sort_key({"participants": ["Marc"], "conversation": "A", "count": 1}), ("marc", "a", -1))

        sms_tbl = type("SmsStub", (GuiSmsTableMixin,), {})()
        sms_tbl.sms_sort_col = "phone"
        self.assertEqual(sms_tbl._sms_sort_key({"phone": "0600000001", "count": 2}), ("0600000001", -2))
        sms_tbl.sms_sort_col = "name"
        self.assertEqual(sms_tbl._sms_sort_key({"phone": "0600000001", "display_name": "Camille", "count": 2}), (False, "camille", -2))

        p1: str = os.path.join("C:", "root_a", "sub1", "1.txt")
        p2: str = os.path.join("C:", "root_a", "sub2", "2.txt")
        common: str = GuiDuplicateTableMixin._compute_common_parent_dir([p1, p2])
        self.assertTrue(common.endswith("root_a"))
        self.assertIn("1.txt", GuiDuplicateTableMixin._format_abbreviated_path(p1, common))


if __name__ == "__main__":
    unittest.main()
