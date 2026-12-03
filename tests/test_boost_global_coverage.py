# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires ciblés sur text_utils, dialogues/tableaux GUI et points d'entrée CLI."""

import os
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.gui_table_helpers import TreeviewTableHelper
import doc_anonymizer.gui_tables as gui_tables_mod
import doc_anonymizer.masker_lexicons as masker_lex_mod
from doc_anonymizer.text_utils import DocumentTextUtils
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsDialog
import tools.check_code_rules as ccr
import tools.complete_manual_contacts as cmc
import tools.copy_unmasked_transcriptions as cut
import tools.generate_pdf_guide as gpg
import tools.install_desktop_shortcut as ids
import tools.restore_transcription_names as rtn
import tools.run_tests_clip as rtc
import tools.sync_contacts as sc


class TestTextUtilsAndGuiHelpers(unittest.TestCase):
    """Vérifie le nettoyage HTML/WebVTT, les périodes, les identifiants et les modales."""

    def test_html_and_webvtt_conversion_to_plain_text(self) -> None:
        raw_html: str = (
            "<div><style>.x{color:red}</style>"
            '<p>Bonjour <at data-email="camille@exemple.invalid">Camille</at><br/>'
            "Cordialement.</p></div>"
        )
        plain: str = DocumentTextUtils.html_to_plain_text(raw_html)
        self.assertIn("@Camille (camille@exemple.invalid)", plain)
        self.assertNotIn("color:red", plain)
        self.assertEqual(DocumentTextUtils.html_to_plain_text(""), "")

        vtt_raw: str = (
            "WEBVTT\n\n1\n01:05.200 --> 01:09.000\n"
            "<v Marc L.>Bonjour à tous</v>\n\n"
            "00:02:10.000 --> 00:02:12.000\nNote sans balise\n"
        )
        parsed_vtt: str = DocumentTextUtils.parse_teams_vtt_content(vtt_raw)
        self.assertIn("[00:01:05] Marc L. : Bonjour à tous", parsed_vtt)
        self.assertIn("[00:02:10] Note sans balise", parsed_vtt)
        self.assertEqual(DocumentTextUtils.parse_teams_vtt_content(""), "")
    def test_period_fallback_and_filter_contacts_loading(self) -> None:
        self.assertEqual(DocumentTextUtils.period_from_timestamp(1e30), "Date_Inconnue")
        self.assertEqual(DocumentTextUtils.resolve_file_period("sans date"), "Date_Inconnue")

        with tempfile.TemporaryDirectory(prefix="test_tu_cov_") as tmp_d:
            f_txt: str = os.path.join(tmp_d, "sans_date_nom.txt")
            with open(f_txt, "w", encoding="utf-8") as f_out:
                f_out.write("Contenu neutre\n")
            self.assertNotEqual(DocumentTextUtils.resolve_file_period("neutre", file_path=f_txt), "")

            c_file: str = os.path.join(tmp_d, "contacts_filter.txt")
            with open(c_file, "w", encoding="utf-8") as f_c:
                f_c.write("# Commentaire\n06 00 00 00 01 = Camille D.\ntest1@exemple.invalid = Marc L.\n")
            mapping, aliases = DocumentTextUtils.load_filter_contacts(c_file)
            self.assertEqual(mapping.get("0600000001"), "Camille D.")
            self.assertIn("Marc L.", aliases)
            self.assertEqual(DocumentTextUtils.load_filter_contacts(""), ({}, set()))

    def test_table_identifier_deduplication_and_settings_dialog_save(self) -> None:
        self.assertIsNotNone(gui_tables_mod.ContactsAndSmsTablesMixin)
        self.assertTrue(hasattr(masker_lex_mod.MaskerLexicons, "SAFE_UPPER_WORDS"))

        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
            ["0600000001", "+33 6 00 00 00 01", "test1@exemple.invalid", "TEST1@EXEMPLE.INVALID", ""]
        )
        self.assertEqual(phones_s, "06 00 00 00 01")
        self.assertEqual(emails_s, "test1@exemple.invalid")

        with tempfile.TemporaryDirectory(prefix="test_ws_dlg_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write("[anonymization]\nmask_ssn = true\n")
            saved_calls: list[int] = []
            try:
                root = tk.Tk()
                root.withdraw()
            except tk.TclError as exc:
                self.skipTest(f"Environnement headless : {exc}")
            try:
                dlg = WorkspaceSettingsDialog(root, ini_p, on_saved=lambda: saved_calls.append(1))
                dlg.birth_dates_var.set("14/07/1985")
                dlg.extra_locs_var.set("Ville-Alpha")
                dlg.numbered_var.set(True)
                dlg.whisper_var.set("small")
                dlg._save()
                self.assertEqual(saved_calls, [1])
            finally:
                root.destroy()
class TestToolsCliEntrypoints(unittest.TestCase):
    """Vérifie les points d'entrée CLI des outils d'administration et de test."""

    def test_code_rules_and_runner_argument_parsers(self) -> None:
        self.assertEqual(ccr.main(["--fix-spdx"]), 0)
        self.assertEqual(
            rtc._extract_test_id("test_demo (tests.test_mod.Suite) (timeout > 35s)"),
            "tests.test_mod.Suite.test_demo",
        )
        self.assertEqual(rtc._parse_failed('["tests.test_mod.Suite.test_a"]'), ["tests.test_mod.Suite.test_a"])
        self.assertEqual(rtc._parse_failed("tests.test_mod.Suite.test_b"), ["tests.test_mod.Suite.test_b"])

    def test_sync_complete_pdf_restore_and_shortcut_cli_mains(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_cli_tools_") as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            src_contacts: str = os.path.join(tmp_d, "src_contacts.txt")
            dst_contacts: str = os.path.join(tmp_d, "out", "contacts.txt")
            manual_contacts: str = os.path.join(tmp_d, "out", "manual.txt")
            with open(src_contacts, "w", encoding="utf-8") as f_sc:
                f_sc.write("Utilisateur_A = Utilisateur A.\n")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[paths]\nroot_dir = .\ncontacts_file = out/contacts.txt\n"
                    "manual_contacts_file = out/manual.txt\n"
                    "transcriptions_dir = transcriptions\n"
                    "audit_report_file = audits/audit.txt\n"
                )

            with patch.object(sys, "argv", ["sync_contacts.py", "-s", src_contacts, "-d", dst_contacts, "-m", manual_contacts]):
                sc.main()
            self.assertTrue(os.path.isfile(manual_contacts))

            with open(manual_contacts, "a", encoding="utf-8") as f_m:
                f_m.write("Contact_Test_1 = \n")
            with patch.object(sys, "argv", ["complete_manual_contacts.py", "-c", ini_p]):
                cmc.main()

            md_p: str = os.path.join(tmp_d, "guide.md")
            pdf_p: str = os.path.join(tmp_d, "guide.pdf")
            with open(md_p, "w", encoding="utf-8") as f_md:
                f_md.write("# Guide\n\nParagraphe de test.\n")
            with patch.object(sys, "argv", ["generate_pdf_guide.py", md_p, "-o", pdf_p]):
                gpg.main()
            self.assertTrue(os.path.isfile(pdf_p))

            with patch.object(sys, "argv", ["restore_transcription_names.py", "-c", ini_p]):
                rtn.main()
            list_p: str = os.path.join(tmp_d, "liste.txt")
            with open(list_p, "w", encoding="utf-8") as f_l:
                f_l.write("2024-05/Documents/inexistant.txt\n")
            with patch.object(sys, "argv", ["copy_unmasked_transcriptions.py", "-c", ini_p, "-l", list_p, "-o", os.path.join(tmp_d, "copies")]):
                cut.main()
            with patch("tools.install_desktop_shortcut.create_windows_shortcut", return_value="ok.lnk"), patch(
                "tools.install_desktop_shortcut.create_linux_desktop_entry", return_value="ok.desktop"
            ), patch("os.path.expanduser", return_value=tmp_d):
                self.assertEqual(ids.main(), 0)


if __name__ == "__main__":
    unittest.main()
