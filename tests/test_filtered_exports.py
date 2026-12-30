# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de l'exclusion stricte des SMS/e-mails non gardés et régénération d'exports."""

import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_selection_store import ContactSelectionStore
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner


class TestFilteredExportsRegeneration(unittest.TestCase):
    """Vérifie l'exclusion des contacts/SMS/e-mails écartés et la régénération des exports."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_filt_exp_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        with open(
            os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8"
        ) as f_p:
            f_p.write("camille\nmarc\nsophie\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    @staticmethod
    def _seed_mixed_sources(src_dir: str) -> tuple[str, str, str]:
        """Crée des sources SMS, e-mails, Google Chat et WhatsApp mixtes."""
        sms_xml: str = os.path.join(src_dir, "sms_backup.xml")
        orig_xml: str = (
            '<?xml version="1.0" encoding="UTF-8"?>\n<smses count="3">\n'
            '  <sms address="+33 6 00 00 00 01" date="1718442000000" type="1" body="SMS autorise Camille." />\n'
            '  <mms address="0699999999~0033600000001" date="1718442050000" body="MMS groupe autorise." />\n'
            '  <sms address="0699999999" date="1718442100000" type="1" body="SMS blackliste secret." />\n'
            "</smses>\n"
        )
        with open(sms_xml, "w", encoding="utf-8") as f_xml:
            f_xml.write(orig_xml)
        with open(
            os.path.join(src_dir, "2024-06-01_kept.eml"), "w", encoding="utf-8"
        ) as f_e1:
            f_e1.write(
                "From: camille@exemple.invalid\nTo: moi@exemple.invalid\nDate: Sat, 01 Jun 2024 10:00:00 +0200\nSubject: OK\n\nMail autorise.\n"
            )
        with open(
            os.path.join(src_dir, "2024-06-02_excl.eml"), "w", encoding="utf-8"
        ) as f_e2:
            f_e2.write(
                "From: intrus@exemple.invalid\nTo: moi@exemple.invalid\nDate: Sun, 02 Jun 2024 10:00:00 +0200\nSubject: KO\n\nMail blackliste secret.\n"
            )
        with open(
            os.path.join(src_dir, "chat_gchat.json"), "w", encoding="utf-8"
        ) as f_ch:
            json.dump(
                {
                    "name": "Projet",
                    "messages": [
                        {
                            "creator": {
                                "name": "Camille Dupont",
                                "email": "camille@exemple.invalid",
                            },
                            "created_date": "2024-06-03T10:00:00Z",
                            "text": "Chat autorise.",
                        },
                        {
                            "creator": {
                                "name": "Marc Blackliste",
                                "email": "marc@exemple.invalid",
                            },
                            "created_date": "2024-06-03T10:05:00Z",
                            "text": "Chat blackliste secret.",
                        },
                    ],
                },
                f_ch,
            )
        wa_txt: str = os.path.join(
            src_dir, "Discussion WhatsApp avec Camille Dupont.txt"
        )
        with open(wa_txt, "w", encoding="utf-8") as f_wa:
            f_wa.write(
                "12/06/2024, 10:00 - Camille Dupont: Message WA autorise.\n"
                "12/06/2024, 10:05 - Marc Blackliste: Message WA blackliste secret.\n"
            )
        return sms_xml, orig_xml, wa_txt
    def test_excluded_sms_emails_and_chats_never_exported_and_regenerated(self) -> None:
        """Vérifie zéro fuite dans les lots, source intacte et régénération filtered_exports/."""
        ini_p: str = self.ctrl.create_workspace("Dossier_Filtre_Strict")
        paths = self.ctrl.resolve_workspace_paths(ini_p)
        ContactSelectionStore.save_selection(
            paths,
            [
                {
                    "display_name": "Camille Dupont",
                    "decision": "keep",
                    "identifiers": ["0600000001", "camille@exemple.invalid"],
                }
            ],
        )
        sms_xml, orig_xml, wa_txt = self._seed_mixed_sources(paths["sources_dir"])
        DocAnonymizerPipelineRunner(
            PipelineConfig(ini_p), prevent_sleep=False
        ).run_all()
        with open(sms_xml, "r", encoding="utf-8") as f_src_check:
            self.assertEqual(f_src_check.read(), orig_xml)
        merged_lots: str = ""
        for rp, _, files in os.walk(paths["results_dir"]):
            for fn in sorted(files):
                if fn.endswith(".txt"):
                    with open(os.path.join(rp, fn), "r", encoding="utf-8") as f_r:
                        merged_lots += f_r.read() + "\n"
        for expected in (
            "SMS autorise Camille.",
            "Mail autorise.",
            "Chat autorise.",
            "Message WA autorise.",
        ):
            self.assertIn(expected, merged_lots)
        self.assertNotIn("blackliste secret", merged_lots)
        filt_dir: str = os.path.join(paths["workspace_root"], "filtered_exports")
        with open(
            os.path.join(filt_dir, "SMS", "sms_backup.xml"), "r", encoding="utf-8"
        ) as f_fx:
            xml_out: str = f_fx.read()
        self.assertIn('count="2"', xml_out)
        self.assertIn("MMS groupe autorise.", xml_out)
        self.assertNotIn("blackliste secret", xml_out)
        with open(
            os.path.join(filt_dir, "Chats", "chat_gchat.json"), "r", encoding="utf-8"
        ) as f_fc:
            chat_out = json.load(f_fc)
        self.assertEqual(len(chat_out["messages"]), 1)
        self.assertEqual(chat_out["messages"][0]["text"], "Chat autorise.")
        with open(
            os.path.join(filt_dir, "Chats", os.path.basename(wa_txt)),
            "r",
            encoding="utf-8",
        ) as f_wf:
            wa_out: str = f_wf.read()
        self.assertIn("Message WA autorise.", wa_out)
        self.assertNotIn("blackliste secret", wa_out)

    def test_empty_whitelist_blocks_all_sms_and_emails_strictly(self) -> None:
        """Vérifie qu'une liste blanche vide bloque 100 % des SMS et courriels."""
        ini_p: str = self.ctrl.create_workspace("Dossier_Tout_Exclu")
        paths = self.ctrl.resolve_workspace_paths(ini_p)
        src_dir: str = paths["sources_dir"]
        ContactSelectionStore.save_selection(paths, [])
        with open(os.path.join(src_dir, "sms.xml"), "w", encoding="utf-8") as f_xml:
            f_xml.write(
                '<smses><sms address="0600000001" date="1718442000000" type="1" body="SMS bloqué." /></smses>'
            )
        with open(
            os.path.join(src_dir, "2024-06-01_mail.eml"), "w", encoding="utf-8"
        ) as f_eml:
            f_eml.write(
                "From: camille@exemple.invalid\nDate: Sat, 01 Jun 2024 10:00:00 +0200\nSubject: X\n\nMail bloqué.\n"
            )
        DocAnonymizerPipelineRunner(
            PipelineConfig(ini_p), prevent_sleep=False
        ).run_all()
        visible_entries = [
            e for e in os.listdir(paths["results_dir"]) if not e.startswith(".")
        ]
        self.assertEqual(visible_entries, [])
        self.assertFalse(
            os.path.exists(os.path.join(paths["workspace_root"], "filtered_exports"))
        )


if __name__ == "__main__":
    unittest.main()
