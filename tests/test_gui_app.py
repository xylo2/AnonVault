# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import json
import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import zipfile

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.gui_dialogs import BeforeAfterPreviewDialog, ExportGuideDialog
import gui_anonymizer
from tests.gui_test_helpers import acquire_shared_gui_app, release_shared_gui_app


class TestAnonymizerGuiApp(unittest.TestCase):
    """Vérifie le parcours GUI complet, le filtrage SMS, les dialogues et l'accessibilité."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_gui_app_")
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
            self.app: gui_anonymizer.AnonymizerGuiApp = acquire_shared_gui_app(
                self.tmp_root
            )
        except tk.TclError as exc:
            gui_anonymizer.ROOT_DIR = self._orig_root
            shutil.rmtree(self.tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")

    def tearDown(self) -> None:
        release_shared_gui_app(getattr(self, "app", None))
        gui_anonymizer.ROOT_DIR = self._orig_root
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _create_and_open_test_workspace(self, name: str = "Dossier_Test_2026") -> str:
        self.app.gate_new_name_var.set(name)
        self.app._confirm_gate_and_workspace()
        return self.app.current_ini_var.get()

    def test_deanon_and_lawyer_pack_end_to_end_gui_flow(self) -> None:
        """Vérifie la désanonymisation d'un retour IA et l'export Pack Avocat depuis la GUI."""
        ini_path: str = self._create_and_open_test_workspace(
            "Dossier_Deanon_Avocat_GUI"
        )
        paths = self.app.controller.resolve_workspace_paths(ini_path)
        with open(paths["mapping_file"], "w", encoding="utf-8") as f_m:
            json.dump(
                {
                    "Camille Dupont": {
                        "alias": "Camille D.",
                        "real_name": "Camille Dupont",
                    }
                },
                f_m,
            )
        raw_txt: str = os.path.join(
            paths["transcriptions_dir"], "2024-06", "Documents", "piece_1.txt"
        )
        os.makedirs(os.path.dirname(raw_txt), exist_ok=True)
        with open(raw_txt, "w", encoding="utf-8") as f_tr:
            f_tr.write("Compte rendu nominatif de Camille Dupont.\n")
        ai_reply: str = os.path.join(self.tmp_root, "synthese_ia.txt")
        with open(ai_reply, "w", encoding="utf-8") as f_ai:
            f_ai.write("Analyse : Camille D. rencontre Dr X. au sujet du dossier.\n")
        self.app.deanon_files = [ai_reply]
        self.app._show_page("deanon")
        idx_dr = next(
            i for i, p in enumerate(self.app.deanon_proposals) if p["token"] == "Dr X."
        )
        self.app.deanon_tree.selection_set(str(idx_dr))
        self.app._on_deanon_row_selected()
        self.app.deanon_edit_val_var.set("Dr Valmont")
        self.app._apply_deanon_row_edit()
        with (
            patch(
                "doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"
            ) as m_info_d,
            patch.object(self.app, "_open_path_in_os") as m_open_d,
        ):
            self.app._export_deanonymized_files()
            self.assertEqual(m_info_d.call_count, 1)
            self.assertEqual(m_open_d.call_count, 1)
        nom_file: str = os.path.join(
            paths["workspace_root"], "retour_ia_nominatif", "synthese_ia_nominatif.txt"
        )
        with open(nom_file, "r", encoding="utf-8") as f_nom:
            nom_txt: str = f_nom.read()
        self.assertIn("Camille Dupont", nom_txt)
        self.assertIn("Dr Valmont", nom_txt)
        self.app._set_workflow_mode("lawyer", navigate=False)
        self.app._show_page("export")
        self.app.lawyer_filter_mode_var.set("all")
        with (
            patch(
                "doc_anonymizer.gui_audit_export_mixin.messagebox.showinfo"
            ) as m_info_l,
            patch.object(self.app, "_open_path_in_os") as m_open_l,
        ):
            self.app._export_lawyer_pack()
            self.assertEqual(m_info_l.call_count, 1)
            self.assertEqual(m_open_l.call_count, 1)
        self.assertTrue(
            os.path.isfile(
                os.path.join(
                    paths["workspace_root"], "pack_avocat", "Pack_Avocat_Complet.zip"
                )
            )
        )

    def test_accessibility_and_last_opened_workspace_gate(self) -> None:
        """Vérifie zoom, navigation clavier et pré-sélection du dernier dossier."""
        ini_first: str = self._create_and_open_test_workspace("Affaire_Alpha")
        self.app._adjust_font_scale(0.2)
        self.app._reset_font_scale()
        self.app._advance_from_documents()
        self.assertEqual(self.app.active_page_key, "setup")
        self.app._step_page(-1)
        self.assertEqual(self.app.active_page_key, "documents")
        ini_second: str = self._create_and_open_test_workspace("Affaire_Beta")
        self.assertNotEqual(ini_first, ini_second)
        self.app._refresh_gate_workspace_panel()
        self.assertEqual(self.app.gate_action_var.get(), "open")
        self.assertIn("Affaire_Beta", self.app.gate_existing_var.get())

    def test_zip_warning_audit_preview_and_sms_filtering(self) -> None:
        """Vérifie l'alerte ZIP, les dialogues d'audit et le filtrage SMS."""
        ini_path: str = self._create_and_open_test_workspace("Dossier_Dialogues_SMS")
        self.app._set_workflow_mode("ia", navigate=True)
        paths = self.app.controller.resolve_workspace_paths(ini_path)
        with zipfile.ZipFile(
            os.path.join(paths["sources_dir"], "archive_test.zip"), "w"
        ) as zf:
            zf.writestr("note.txt", "contenu")
        self.app._refresh_workspace_counters()
        self.assertIn("archive_test.zip", self.app.zip_warning_var.get())
        raw_txt: str = os.path.join(
            paths["transcriptions_dir"], "2024-06", "Documents", "bilan.txt"
        )
        os.makedirs(os.path.dirname(raw_txt), exist_ok=True)
        with open(raw_txt, "w", encoding="utf-8") as f_tr:
            f_tr.write("Compte rendu rédigé par Contact_Test_1 pour Utilisateur_A.\n")
        with open(paths["audit_copy_file"], "w", encoding="utf-8") as f_aud:
            f_aud.write("Contact_Test_1 = Contact T.\n")
        self.app._refresh_audit_list()
        self.app.audit_tree.selection_set(
            next(iter(self.app.audit_tree.get_children()))
        )
        self.app._on_audit_row_selected()
        occs = self.app.controller.load_audit_occurrences(ini_path, "Contact_Test_1")
        dlg = BeforeAfterPreviewDialog(
            self.app,
            "Contact_Test_1",
            "Contact T.",
            occs,
            on_approve=self.app._approve_selected_audit,
            on_exclude=self.app._exclude_selected_audit,
        )
        dlg.destroy()
        guide = ExportGuideDialog(self.app, initial_tab=0)
        guide.destroy()
        with open(
            os.path.join(paths["sources_dir"], "contacts.csv"), "w", encoding="utf-8"
        ) as f_c:
            f_c.write(
                "First Name,Last Name,Phone 1 - Value,E-mail 1 - Value\nCamille,Dupont,06 00 00 00 01,contact1@exemple.test\n"
            )
        with open(
            os.path.join(paths["sources_dir"], "backup_sms.xml"), "w", encoding="utf-8"
        ) as f_s:
            f_s.write(
                '<smses count="4"><sms address="+33600000001" body="M1" /><mms address="06 00 00 00 02~06 00 00 00 01" contact_name="Dr Exemple" /><sms address="38600" body="Code" /></smses>'
            )
        self.app._advance_from_documents()
        self.app._save_contact_filter_and_continue()
        self.app._show_page("sms")
        self.app._deselect_short_sms_numbers()
        self.app._save_sms_filter_and_continue()
        with open(
            os.path.join(paths["contacts_dir"], "whitelist_contacts.json"),
            "r",
            encoding="utf-8",
        ) as f_wl:
            saved_wl = json.load(f_wl)
        self.assertIn("0600000001", saved_wl)
        self.assertNotIn("38600", saved_wl)
