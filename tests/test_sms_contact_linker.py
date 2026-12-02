# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'attribution et de la création de contacts SMS à l'Étape 3."""

import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
import gui_anonymizer


class TestSmsContactLinker(unittest.TestCase):
    """Vérifie le rattachement d'un numéro SMS à un contact existant ou nouveau."""

    def setUp(self) -> None:
        """Initialise un environnement GUI et un dossier isolé."""
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_sms_link_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        with open(os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8") as f_p:
            f_p.write("camille\nmarc\n")
        self._orig_root: str = gui_anonymizer.ROOT_DIR
        gui_anonymizer.ROOT_DIR = self.tmp_root
        try:
            self.app = gui_anonymizer.AnonymizerGuiApp()
            self.app.withdraw()
            self.app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        """Détruit la fenêtre Tkinter et nettoie le répertoire temporaire."""
        if hasattr(self, "app") and self.app is not None:
            try:
                self.app.destroy()
            except tk.TclError:
                pass
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)
    def test_gui_assign_existing_and_create_new_contact_for_sms(self) -> None:
        """Vérifie l'association existante, la création manuelle et l'anonymisation."""
        self.app.gate_new_name_var.set("Dossier_SMS_Liaison")
        self.app._confirm_gate_and_workspace()
        ini_p: str = self.app.current_ini_var.get()
        paths = self.app.controller.resolve_workspace_paths(ini_p)

        with open(paths["contacts_file"], "w", encoding="utf-8") as f_c:
            f_c.write("Camille Dupont = Camille D.\n")
        sms_xml: str = os.path.join(paths["sources_dir"], "sms_test.xml")
        with open(sms_xml, "w", encoding="utf-8") as f_s:
            f_s.write(
                '<smses count="2">'
                '<sms address="0600000001" date="1717200000000" type="1" body="Msg 1" />'
                '<sms address="0600000002" date="1717200060000" type="1" body="Msg 2" />'
                "</smses>"
            )

        self.app._show_page("sms")
        self.assertEqual(len(self.app.sms_filter_items), 2)
        self.app.sms_filter_tree.selection_set(("0",))
        self.app._open_sms_assign_contact_dialog()
        dialogs = [w for w in self.app.winfo_children() if w.winfo_class() == "Toplevel"]
        self.assertEqual(len(dialogs), 1)
        dlg = next(iter(dialogs))
        dlg.listbox.selection_set(0)  # type: ignore[attr-defined]
        dlg._confirm_existing()  # type: ignore[attr-defined]

        self.assertEqual(self.app.sms_filter_items[0]["display_name"], "Camille Dupont")
        self.assertTrue(self.app.sms_filter_items[0]["selected"])

        self.app.sms_filter_tree.selection_set(("1",))
        self.app._open_sms_assign_contact_dialog()
        dialogs2 = [w for w in self.app.winfo_children() if w.winfo_class() == "Toplevel"]
        dlg2 = next(iter(dialogs2))
        dlg2.new_name_var.set("Marc Lefevre")  # type: ignore[attr-defined]
        dlg2._confirm_new()  # type: ignore[attr-defined]

        self.assertEqual(self.app.sms_filter_items[1]["display_name"], "Marc Lefevre")
        runner = DocumentAnonymizationRunner(PipelineConfig(ini_p))
        runner.initialize()
        masked = runner.anonymize_text("Appels de 06 00 00 00 01 et 06 00 00 00 02.")
        self.assertIn("Camille D.", masked)
        self.assertIn("Marc L.", masked)


if __name__ == "__main__":
    unittest.main()
