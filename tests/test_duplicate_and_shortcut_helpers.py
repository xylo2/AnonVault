# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier sur doublons, restitution, veille et raccourcis bureau."""

import os
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from common.core_utils import SharedCoreUtils
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.deanon_file_io import DeanonFileIO
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from desktop_app_kit.power_manager import SystemSleepInhibitor
from tools import install_desktop_shortcut as ids


class TestDuplicateAndShortcutHelpers(unittest.TestCase):
    """Vérifie doublons, restitution de fichiers, veille et raccourcis bureau."""

    def test_duplicate_path_discriminators_and_folder_actions(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_dup_paths_") as raw_tmp:
            tmp_d: str = os.path.realpath(raw_tmp)
            p_a: str = os.path.join(tmp_d, "Lot_2023", "facture.pdf")
            p_b: str = os.path.join(tmp_d, "Lot_2024", "facture.pdf")
            common: str = GuiDuplicateTableMixin._compute_common_parent_dir([p_a, p_b])
            self.assertEqual(os.path.normcase(common), os.path.normcase(tmp_d))
            folders = GuiDuplicateTableMixin._extract_discriminator_folders(
                [p_a, p_b], common
            )
            self.assertEqual(folders, ["Lot_2023", "Lot_2024"])
            self.assertIn(
                "Lot_2023", GuiDuplicateTableMixin._format_abbreviated_path(p_a, common)
            )
            self.assertEqual(
                GuiDuplicateTableMixin._compute_common_parent_dir([p_a]), ""
            )
            self.assertEqual(
                GuiDuplicateTableMixin._format_abbreviated_path(p_a, ""), p_a
            )

            shown_pages: list[str] = []
            dummy = SimpleNamespace(
                _dup_common_root=common,
                duplicate_filter_items=[
                    {"group_id": "G1", "path": p_a, "selected": True},
                    {"group_id": "G1", "path": p_b, "selected": False},
                ],
                dup_priority_folder_var=SimpleNamespace(get=lambda: "Lot_2024"),
                status_var=MagicMock(),
                duplicate_filter_tree=MagicMock(),
                current_ini_var=SimpleNamespace(get=lambda: "fake.ini"),
                controller=MagicMock(
                    save_duplicate_file_selection=MagicMock(return_value=(1, 1))
                ),
                _render_duplicate_filter_tree=lambda: None,
                _show_page=shown_pages.append,
                _format_abbreviated_path=GuiDuplicateTableMixin._format_abbreviated_path,
            )
            dummy._item_matches_folder_tag = lambda it, tag: (
                GuiDuplicateTableMixin._item_matches_folder_tag(
                    dummy,
                    it,
                    tag,  # type: ignore[arg-type]
                )
            )
            GuiDuplicateTableMixin._prioritize_duplicate_folder(dummy)  # type: ignore[arg-type]
            self.assertEqual(
                [it["selected"] for it in dummy.duplicate_filter_items], [False, True]
            )
            GuiDuplicateTableMixin._ignore_duplicate_folder(dummy)  # type: ignore[arg-type]
            self.assertEqual(
                [it["selected"] for it in dummy.duplicate_filter_items], [True, False]
            )
            GuiDuplicateTableMixin._toggle_duplicate_row_by_id(dummy, "1")  # type: ignore[arg-type]
            second_item = next(reversed(dummy.duplicate_filter_items))
            self.assertTrue(second_item["selected"])
            GuiDuplicateTableMixin._reset_default_duplicates_selection(dummy)  # type: ignore[arg-type]
            self.assertEqual(
                [it["selected"] for it in dummy.duplicate_filter_items], [True, False]
            )
            GuiDuplicateTableMixin._save_duplicates_and_continue(dummy)  # type: ignore[arg-type]
            self.assertEqual(shown_pages, ["setup"])

    def test_deanon_catalog_io_power_and_shortcut_branches(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_sc_main_") as tmp_d:
            src_txt: str = os.path.join(tmp_d, "rapport.txt")
            with open(src_txt, "w", encoding="utf-8") as f_s:
                f_s.write("Texte de Camille D.\n")
            arch_dir: str = os.path.join(tmp_d, "arch")
            arch_p: str = DeanonFileIO.archive_input_file(src_txt, arch_dir)
            self.assertEqual(DeanonFileIO.archive_input_file(arch_p, arch_dir), arch_p)
            self.assertEqual(
                DeanonFileIO.build_nominative_filename("a_nominatif.txt"),
                "a_nominatif.txt",
            )
            out_dir: str = os.path.join(tmp_d, "out")
            rep_fn = lambda s, _p: s.replace("Camille D.", "Camille Dupont")
            e1: str = DeanonFileIO.export_deanonymized_file(
                src_txt, out_dir, [], rep_fn
            )
            e2: str = DeanonFileIO.export_deanonymized_file(
                src_txt, out_dir, [], rep_fn
            )
            self.assertNotEqual(e1, e2)

            loader = DeanonCatalogLoader({"workspace_root": tmp_d})
            loader.register_date_candidate("2015-06-15", "Test")
            loader.register_location_candidate("Bourg-Beta", "Test")
            loader.vote_person_candidate("Camille D.", "Camille Dupont (Mère)", "Test")
            self.assertIn("2015-06-15", loader.known_dates)
            self.assertIn("Bourg-Beta", loader.known_locations)

            AuditReviewService.approve_audit_mask(
                {
                    "manual_contacts_file": os.path.join(tmp_d, "man.txt"),
                    "audit_copy_file": "",
                    "audit_report_file": "",
                },
                "Valmont",
                "",
            )
            with (
                patch.object(os, "name", "nt"),
                patch("os.path.expanduser", return_value=tmp_d),
                patch(
                    "tools.install_desktop_shortcut.create_windows_shortcut",
                    return_value="ok.lnk",
                ),
            ):
                self.assertEqual(ids.main(), 0)
            with (
                patch.object(os, "name", "posix"),
                patch("os.path.expanduser", return_value=tmp_d),
                patch(
                    "tools.install_desktop_shortcut.create_linux_desktop_entry",
                    return_value="ok.desktop",
                ),
            ):
                self.assertEqual(ids.main(), 0)

        self.assertEqual(
            SharedCoreUtils.normalize_fr_phone("0033612345678"), "0612345678"
        )
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("invalid"), "")
        self.assertEqual(SharedCoreUtils.normalize_email_alias("abc", False), "abc")
        self.assertEqual(SharedCoreUtils.format_duration(45.2), "45.2s")
        with (
            patch.object(os, "name", "posix"),
            patch("subprocess.Popen", side_effect=OSError("no systemd")),
        ):
            SharedCoreUtils._sleep_process = None
            SharedCoreUtils.prevent_sleep(True)
            self.assertIsNone(SharedCoreUtils._sleep_process)
            inh = SystemSleepInhibitor(enabled=True)
            inh._enable_linux()
            self.assertIsNone(inh._linux_proc)


if __name__ == "__main__":
    unittest.main()
