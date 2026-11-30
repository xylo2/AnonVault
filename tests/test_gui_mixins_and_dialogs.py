# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés sur CleanDropdown, startup_error, doublons et catalogues."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
from doc_anonymizer.contact_merger import ContactCatalogMerger
from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
from doc_anonymizer.gui_dropdown import CleanDropdown, make_modern_dropdown
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_startup_error import (
    run_with_optional_error_dialog,
    show_startup_error_dialog,
)


class TestGuiMixinsAndDialogs(unittest.TestCase):
    """Couvre les composants GUI unitaires, doublons et fusion de contacts."""

    def test_dropdown_and_startup_error_dialog(self) -> None:
        """Valide CleanDropdown et show_startup_error_dialog sans blocage."""
        root = tk.Tk()
        try:
            var = tk.StringVar(value="Option A")
            picked: list = []
            dd = CleanDropdown(
                root, var, ["Option A", "Option B"], width=180, command=picked.append
            )
            dd.pack()
            dd._open_menu()
            dd._choose("Option B")
            self.assertEqual((dd.get(), picked), ("Option B", ["Option B"]))
            dd.set("Option A")
            dd.configure(values=["Option A", "Option C"])
            self.assertEqual(dd.get(), "Option A")

            cb = make_modern_dropdown(root, var, ["Option A", "Option C"], width=160)
            self.assertIsNotNone(cb)
        finally:
            root.destroy()

        with patch.object(tk.Tk, "mainloop", lambda self: self.destroy()):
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
        self.assertIn("sub_a", GuiDuplicateTableMixin._format_abbreviated_path(p1, common))
        folders = GuiDuplicateTableMixin._extract_discriminator_folders([p1, p2], common)
        self.assertEqual(folders, ["sub_a", "sub_b"])

        with tempfile.TemporaryDirectory(prefix="test_gui_mix_") as tmp_d:
            c_base: str = os.path.join(tmp_d, "contacts.txt")
            c_chat: str = os.path.join(tmp_d, "disc_chats.txt")
            c_mail: str = os.path.join(tmp_d, "disc_mails.txt")
            c_man: str = os.path.join(tmp_d, "manual.txt")
            with open(c_base, "w", encoding="utf-8") as f_b:
                f_b.write("Camille Dupont = Camille D.\n0600000001 = Camille D.\n")
            with open(c_chat, "w", encoding="utf-8") as f_c:
                f_c.write("Camille Durand = Camille D.\n")
            with open(c_mail, "w", encoding="utf-8") as f_m:
                f_m.write("test1@exemple.invalid = Contact_Mail_001\n")
            with open(c_man, "w", encoding="utf-8") as f_mn:
                f_mn.write("Clinique Val = [ETABLISSEMENT_LIEU_MASQUE]\n14/07/1990 = [DATE_MASQUEE]\n")

            merger = ContactCatalogMerger(
                contacts_file=c_base,
                discovered_chats_file=c_chat,
                discovered_emails_file=c_mail,
                known_first_names={"camille"},
            )
            added, total = merger.merge_all()
            self.assertEqual((added, total), (2, 4))
            with open(c_base, "r", encoding="utf-8") as f_out:
                merged_txt: str = f_out.read()
            self.assertIn("Camille Du.", merged_txt)

            loader = DeanonCatalogLoader({
                "workspace_root": tmp_d,
                "contacts_file": c_base,
                "manual_contacts_file": c_man,
            })
            loader.load_all()
            self.assertIn("Camille D.", loader.alias_to_candidates)
            self.assertIn("[DATE_MASQUEE]", loader.token_to_candidates)
            self.assertIn("[ETABLISSEMENT_LIEU_MASQUE]", loader.token_to_candidates)
