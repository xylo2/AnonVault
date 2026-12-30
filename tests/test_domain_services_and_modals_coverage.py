# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des écrans de désanonymisation, dossier IA, paramètres et modales."""

import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch
import gui_anonymizer
from doc_anonymizer.gui_ai_followup_dialog import AiFollowupPromptDialog
from doc_anonymizer.gui_sms_link_dialog import SmsContactAssignDialog
from doc_anonymizer.gui_sms_preview_dialog import SmsConversationPreviewDialog
from doc_anonymizer.workspace_manager import WorkspaceManager
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsDialog


class TestDomainServicesAndModalsCoverage(unittest.TestCase):
    """Couvre les parcours GUI de désanonymisation, dossier IA, paramètres et modales."""

    def test_deanon_and_dossier_builder_ui_flows(self) -> None:
        """Exerce l'analyse de désanonymisation IA et la constitution de dossier complet."""
        try:
            app = gui_anonymizer.AnonymizerGuiApp(skip_startup_gate=False)
            app.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                app.controller.workspaces_base_dir = tmpdir
                app.controller.ws_manager.workspaces_base_dir = tmpdir
                app.controller.ws_manager._last_ws_state_file = os.path.join(
                    tmpdir, ".last.json"
                )
                app._refresh_gate_workspace_panel()
                app.gate_new_name_var.set("Affaire_Deanon_UI")
                app._confirm_gate_and_workspace()
                ini_p = app.current_ini_var.get()
                paths = app.controller.resolve_workspace_paths(ini_p)

                with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                    f_m.write("Camille Dupont = Camille D.\n")
                trans_p = os.path.join(
                    paths["transcriptions_dir"],
                    "2026-03",
                    "Documents",
                    "attestation.txt",
                )
                os.makedirs(os.path.dirname(trans_p), exist_ok=True)
                with open(trans_p, "w", encoding="utf-8") as f_t:
                    f_t.write("Attestation rédigée par Camille Dupont le 10/03/2026.\n")

                ai_return_p = os.path.join(tmpdir, "retour_ia.txt")
                with open(ai_return_p, "w", encoding="utf-8") as f_ai:
                    f_ai.write(
                        "Synthèse : Camille D. confirme les faits (2026-03/Documents/attestation.txt).\n"
                    )
                app._show_page("deanon")
                app.deanon_files = [ai_return_p]
                app._run_deanon_analysis()
                self.assertTrue(len(app.deanon_proposals) >= 1)
                app.deanon_tree.selection_set("0")
                app._on_deanon_row_selected()
                app.deanon_edit_val_var.set("Camille Dupont")
                app._apply_deanon_row_edit()
                app._toggle_deanon_row_apply()
                app._toggle_deanon_row_apply()

                with (
                    patch("tkinter.messagebox.showinfo"),
                    patch.object(app, "_open_path_in_os"),
                ):
                    app._export_deanonymized_files()
                nom_dir = os.path.join(paths["workspace_root"], "retour_ia_nominatif")
                self.assertTrue(os.path.isdir(nom_dir))

                app._show_page("dossier_builder")
                app.txt_dossier_ai_input.insert(
                    "1.0",
                    "Compte-rendu : Camille D. est citée dans 2026-03/Documents/attestation.txt.\n",
                )
                app._analyze_dossier_builder_text()
                self.assertEqual(len(app.dossier_cited_items), 1)
                app._toggle_dossier_piece_by_id("0")
                app._toggle_dossier_piece_by_id("0")
                with (
                    patch("tkinter.messagebox.showinfo"),
                    patch.object(app, "_open_path_in_os"),
                ):
                    app._export_complete_dossier_ui()
                self.assertTrue(
                    os.path.isdir(
                        os.path.join(paths["workspace_root"], "dossier_complet_ia")
                    )
                )
                app._clear_dossier_builder()
                app._clear_deanon_files()
        finally:
            app.destroy()

    def test_workspace_settings_and_modal_dialogs(self) -> None:
        """Exerce WorkspaceSettingsDialog, AiFollowupPromptDialog et les modales SMS."""
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            self.skipTest("Affichage Tkinter indisponible")
            return
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                ini_p = WorkspaceManager(tmpdir).create_workspace("Affaire_Params")
                saved_flag: list[bool] = []
                dlg_cfg = WorkspaceSettingsDialog(
                    root, ini_path=ini_p, on_saved=lambda: saved_flag.append(True)
                )
                dlg_cfg.birth_dates_var.set("14/07/1985")
                dlg_cfg.extra_locs_var.set("Boulon")
                dlg_cfg.numbered_var.set(True)
                dlg_cfg.date_from_var.set("01/01/2025")
                dlg_cfg.date_to_var.set("31/12/2026")
                dlg_cfg._save()
                self.assertEqual(saved_flag, [True])
            events: list[str] = []
            with patch("tkinter.messagebox.showinfo"):
                dlg_ai = AiFollowupPromptDialog(
                    root,
                    raw_ai_text="Quelle pièce justificative manque-t-il ?",
                    recent_batches=["batch_01/anonymized_part_001.txt"],
                    on_anonymize_notes=lambda txt: txt.replace("Camille", "Camille D."),
                )
                dlg_ai.txt_notes.insert("1.0", "Courrier de Camille")
                dlg_ai._regenerate_preview()
                dlg_ai._copy_prompt()
                dlg_ai.destroy()

            dlg_sms = SmsConversationPreviewDialog(
                root,
                phone="0600000001",
                display_name="Camille Dupont",
                preview_data={
                    "total": 2,
                    "first": [
                        {
                            "date": "01/01/2026 10:00",
                            "direction": "Reçu",
                            "body": "Bonjour",
                        }
                    ],
                    "last": [
                        {
                            "date": "01/01/2026 10:05",
                            "direction": "Envoyé",
                            "body": "Merci",
                        }
                    ],
                },
                on_keep=lambda: events.append("keep"),
                on_exclude=lambda: events.append("exclude"),
            )
            dlg_sms._handle_keep()
            self.assertEqual(events, ["keep"])

            dlg_link = SmsContactAssignDialog(
                root,
                phone="0600000009",
                contacts=[
                    {"display_name": "Camille Dupont", "identifiers": ["0600000001"]}
                ],
                on_assign_existing=lambda c: events.append(str(c["display_name"])),
                on_create_new=lambda n: events.append(n),
            )
            dlg_link.new_name_var.set("Nouveau Contact")
            dlg_link._confirm_new()
            self.assertIn("Nouveau Contact", events)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
