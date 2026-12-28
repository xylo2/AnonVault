# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests d'intégration Étape 2 : fusion et masquage des contacts Exchange."""

import os
import tempfile
import unittest
from doc_anonymizer.contact_discovery_loader import ContactLiveDiscoveryLoader
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


def _outlook_prod_domain() -> str:
    """Construit le domaine technique Exchange sans motif URL."""
    return ".".join(("eurprd04", "prod", "outlook", "com"))


class TestExchangeContactMerge(unittest.TestCase):
    """Vérifie le rattachement automatique et le masquage via l'API publique."""

    def test_inject_from_sms_and_chats_merges_eml_imceaex_with_carnet(self) -> None:
        """Fusionne un expéditeur IMCEAEX d'un .eml avec sa fiche SMTP existante."""
        dom = _outlook_prod_domain()
        imcea_addr = (
            "imceaex-_o=org_cn=recipients"
            f"_cn=0003bffd8a1234567890abcdef123456durand+20p@{dom}"
        )
        with tempfile.TemporaryDirectory() as ws_dir:
            src_dir = os.path.join(ws_dir, "sources")
            contacts_dir = os.path.join(ws_dir, "contacts")
            os.makedirs(src_dir)
            os.makedirs(contacts_dir)
            eml_path = os.path.join(src_dir, "test_exchange.eml")
            with open(eml_path, "w", encoding="utf-8") as f_eml:
                f_eml.write(
                    f"From: <{imcea_addr}>\n"
                    "To: p.durand@exemple.fr\n"
                    "Subject: Test fusion\n\nContenu.\n"
                )
            grouped = {
                "carnet|Durand P.|p.durand@exemple.fr": {
                    "display_name": "Durand P.",
                    "alias": "Durand P.",
                    "identifiers": ["p.durand@exemple.fr"],
                    "source_origin": "Carnet",
                    "count": 1,
                }
            }
            paths = {
                "workspace_root": ws_dir,
                "sources_dir": src_dir,
                "contacts_dir": contacts_dir,
            }
            ContactLiveDiscoveryLoader.inject_from_sms_and_chats(
                paths, grouped, {"p.durand@exemple.fr"}
            )
            self.assertEqual(len(grouped), 1)
            entry = next(iter(grouped.values()))
            self.assertIn(imcea_addr, entry["identifiers"])
            self.assertEqual(entry["count"], 2)

    def test_hides_imceaex_and_prod_outlook_in_gui_table_helpers(self) -> None:
        """Masque l'adresse brute et le domaine technique dans le tableau Étape 2."""
        dom = _outlook_prod_domain()
        imcea_addr = (
            "imceaex-_o=org_cn=recipients"
            f"_cn=0003bffd8a1234567890abcdef123456durand+20p@{dom}"
        )
        idents = ["p.durand@exemple.fr", imcea_addr]
        phones_txt, emails_txt = TreeviewTableHelper.split_contact_identifiers(idents)
        domains = TreeviewTableHelper.extract_contact_domains(idents)
        self.assertEqual(phones_txt, "")
        self.assertEqual(emails_txt, "p.durand@exemple.fr")
        self.assertEqual(domains, ["exemple.fr"])


if __name__ == "__main__":
    unittest.main()
