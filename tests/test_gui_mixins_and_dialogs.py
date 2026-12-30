# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur CleanDropdown, startup_error, doublons et catalogues."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch
from doc_anonymizer.contact_merger import ContactCatalogMerger
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.gui_dropdown import CleanDropdown, make_modern_dropdown
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_startup_error import (
    run_with_optional_error_dialog,
    show_startup_error_dialog,
)
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestGuiMixinsAndDialogs(unittest.TestCase):
    """Couvre les composants GUI unitaires, doublons et fusion de contacts."""

    def test_dropdown_and_startup_error_dialog(self) -> None:
        """Valide CleanDropdown et show_startup_error_dialog sans blocage."""
        with tempfile.TemporaryDirectory(prefix="test_dd_") as tmp_d:
            root = acquire_shared_gui_app(tmp_d)
            try:
                var = tk.StringVar(value="Option A")
                picked: list = []
                dd = CleanDropdown(
                    root,
                    var,
                    ["Option A", "Option B"],
                    width=180,
                    command=picked.append,
                )
                dd._open_menu()
                dd._choose("Option B")
                self.assertEqual((dd.get(), picked), ("Option B", ["Option B"]))
                dd.set("Option A")
                dd.configure(values=["Option A", "Option C"])
                self.assertEqual(dd.get(), "Option A")
                cb = make_modern_dropdown(
                    root, var, ["Option A", "Option C"], width=160
                )
                self.assertIsNotNone(cb)
            finally:
                release_shared_gui_app(root)

        with patch.object(
            tk,
            "Tk",
            side_effect=lambda: MagicMock(mainloop=lambda: None, destroy=lambda: None),
        ):
            show_startup_error_dialog(RuntimeError("Test boom"), "Trace", ".")
            rc = run_with_optional_error_dialog(
                lambda: (_ for _ in ()).throw(ValueError("Err")),
                ".",
                enable_gui_errors=True,
            )
            self.assertEqual(rc, 1)

    def test_duplicate_helpers_merger_and_deanon_catalog(self) -> None:
        """Valide GuiDuplicateTableMixin, ContactCatalogMerger et DeanonCatalogLoader."""
        p1: str = os.path.join("C:", "dossiers", "aff", "sub_a", "doc.pdf")
        p2: str = os.path.join("C:", "dossiers", "aff", "sub_b", "doc.pdf")
        common: str = GuiDuplicateTableMixin._compute_common_parent_dir([p1, p2])
        self.assertTrue(common.endswith("aff"))
        self.assertEqual(
            GuiDuplicateTableMixin._extract_discriminator_folders([p1, p2], common),
            ["sub_a", "sub_b"],
        )
        with tempfile.TemporaryDirectory(prefix="test_gui_mix_") as tmp_d:
            c_base, c_chat, c_mail, c_man = [
                os.path.join(tmp_d, n)
                for n in (
                    "contacts.txt",
                    "disc_chats.txt",
                    "disc_mails.txt",
                    "manual.txt",
                )
            ]
            with open(c_base, "w", encoding="utf-8") as f_b:
                f_b.write("Camille Dupont = Camille D.\n0600000001 = Camille D.\n")
            with open(c_chat, "w", encoding="utf-8") as f_c:
                f_c.write("Camille Durand = Camille D.\n")
            with open(c_mail, "w", encoding="utf-8") as f_m:
                f_m.write("test1@exemple.invalid = Contact_Mail_001\n")
            with open(c_man, "w", encoding="utf-8") as f_mn:
                f_mn.write(
                    "Clinique Val = [ETABLISSEMENT_LIEU_MASQUE]\n14/07/1990 = [DATE_MASQUEE]\n"
                )
            merger = ContactCatalogMerger(
                contacts_file=c_base,
                discovered_chats_file=c_chat,
                discovered_emails_file=c_mail,
                known_first_names={"camille"},
            )
            self.assertEqual(merger.merge_all(), (2, 4))
            loader = DeanonCatalogLoader(
                {
                    "workspace_root": tmp_d,
                    "contacts_file": c_base,
                    "manual_contacts_file": c_man,
                }
            )
            loader.load_all()
            self.assertIn("Camille D.", loader.alias_to_candidates)
