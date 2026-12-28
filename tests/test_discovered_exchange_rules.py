# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Test d'intégration bout-en-bout : .eml IMCEAEX -> règles d'anonymisation."""

import os
import tempfile
from types import SimpleNamespace
import unittest
from doc_anonymizer.discovered_contacts_builder import (
    DiscoveredEmailContactsBuilder,
)


def _outlook_prod_domain() -> str:
    """Construit le domaine technique Exchange sans motif URL."""
    return ".".join(("eurprd04", "prod", "outlook", "com"))


class TestDiscoveredExchangeRules(unittest.TestCase):
    """Vérifie build_or_update() de bout en bout sur une archive e-mail."""

    def test_build_or_update_writes_imceaex_alias_from_eml_archive(self) -> None:
        """Génère la règle imceaex = Alias dans discovered_email_contacts.txt."""
        dom = _outlook_prod_domain()
        imcea_addr = (
            "imceaex-_o=org_cn=recipients"
            f"_cn=0003bffd8a1234567890abcdef123456lefevre+20c@{dom}"
        )
        with tempfile.TemporaryDirectory() as ws_dir:
            src_dir = os.path.join(ws_dir, "sources")
            out_dir = os.path.join(ws_dir, "output_contacts")
            os.makedirs(src_dir)
            os.makedirs(out_dir)
            cfg_path = os.path.join(ws_dir, "config.ini")
            all_emails_path = os.path.join(out_dir, "all_emails.txt")
            disc_path = os.path.join(out_dir, "discovered_email_contacts.txt")
            inv_path = os.path.join(out_dir, "contacts.txt")
            for p_empty in (cfg_path, all_emails_path, inv_path):
                with open(p_empty, "w", encoding="utf-8") as f_p:
                    f_p.write("")
            eml_path = os.path.join(src_dir, "archive_exchange.eml")
            with open(eml_path, "w", encoding="utf-8") as f_eml:
                f_eml.write(
                    f"From: <{imcea_addr}>\n"
                    "To: contact@exemple.fr\n"
                    "Subject: Test anonymisation\n\nMessage.\n"
                )
            cfg = SimpleNamespace(
                config_path=cfg_path,
                sources_dir=src_dir,
                all_emails_file=all_emails_path,
                discovered_contacts_file=disc_path,
                inverted_output_file=inv_path,
            )
            added, total = DiscoveredEmailContactsBuilder(cfg).build_or_update()
            self.assertGreaterEqual(added, 1)
            self.assertGreaterEqual(total, 1)
            with open(disc_path, "r", encoding="utf-8") as f_disc:
                content = f_disc.read()
            self.assertIn(f"{imcea_addr} = Lefevre C.", content)
            self.assertIn("Lefevre C = Lefevre C.", content)


if __name__ == "__main__":
    unittest.main()
