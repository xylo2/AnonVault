# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests de découverte et d'injection des contacts d'archives mail."""

import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.discovered_contacts_builder import (
    DiscoveredEmailContactsBuilder,
)
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("TextAnonymizer")

from text_anonymizer import SensitiveTextMasker  # noqa: E402


class TestDiscoveredEmailArchives(unittest.TestCase):
    """Vérifie l'enrichissement des contacts depuis les archives mail."""

    @staticmethod
    def _build_workspace_fixture(tmp_dir: str) -> tuple[SimpleNamespace, str]:
        """Prépare un espace temporaire avec archive .mbox et configuration."""
        src_dir = os.path.join(tmp_dir, "sources")
        out_dir = os.path.join(tmp_dir, "output")
        os.makedirs(src_dir, exist_ok=True)
        os.makedirs(out_dir, exist_ok=True)
        mbox_path = os.path.join(src_dir, "boite_exemple.mbox")
        with open(mbox_path, "w", encoding="utf-8") as f_mbox:
            f_mbox.write(
                "From ronan.levalois@exemple.fr Mon Jan 01 10:00:00 2024\n"
                "From: LEVALOIS Ronan <ronan.levalois@exemple.fr>\n"
                "To: Fatima BEN DARWIN <fatima.bendarwin@exemple.fr>\n"
                "Subject: Test\n\nCorps.\n"
            )
        all_emails_file = os.path.join(out_dir, "all_found_emails.txt")
        with open(all_emails_file, "w", encoding="utf-8") as f_em:
            f_em.write("ronan.levalois@exemple.fr\n")
        cfg = SimpleNamespace(
            config_path=os.path.join(tmp_dir, "config.json"),
            sources_dir=src_dir,
            discovered_contacts_file=os.path.join(
                out_dir, "discovered_email_contacts.txt"
            ),
            all_found_emails_file=all_emails_file,
            contacts_file=os.path.join(out_dir, "contacts.txt"),
            discovered_chats_file=os.path.join(out_dir, "chats.txt"),
            manual_contacts_file=os.path.join(out_dir, "manual.txt"),
            first_names_file="",
            locations_file="",
            villes_file="",
            excluded_words_file="",
            surname_collisions_file="",
            known_first_names={"ronan", "fatima"},
            excluded_words=set(),
            surname_collisions=set(),
            masked_locations=set(),
            masked_birth_dates=[],
            custom_birth_date_pattern=None,
            mask_ssn=True,
            mask_addresses=True,
            mask_urls=True,
            mask_financial_and_admin_ids=True,
            numbered_placeholders=False,
        )
        return cfg, mbox_path

    def test_archive_contacts_injected_and_used_in_anonymization(self) -> None:
        """Extrait e-mails et noms d'une archive .mbox et les masque ensuite."""
        with tempfile.TemporaryDirectory(prefix="test_arch_disc_") as tmp_dir:
            cfg, mbox_path = self._build_workspace_fixture(tmp_dir)
            fake_meta = {
                mbox_path: {
                    "contacts": {
                        "ronan.levalois@exemple.fr": "LEVALOIS Ronan",
                        "fatima.bendarwin@exemple.fr": "Fatima BEN DARWIN",
                    }
                }
            }
            with patch.object(
                EmailArchiveIndexCache,
                "inspect_many_cached",
                return_value=fake_meta,
            ):
                added, total = DiscoveredEmailContactsBuilder(
                    cfg
                ).build_or_update()

            self.assertGreaterEqual(added, 3)
            self.assertGreaterEqual(total, 4)
            with open(
                cfg.discovered_contacts_file, "r", encoding="utf-8"
            ) as f_disc:
                content = f_disc.read()
            self.assertIn("LEVALOIS Ronan = Ronan L.", content)
            self.assertIn("Fatima BEN DARWIN = Fatima B. D.", content)

            rules = ContactRulesLoader(cfg)
            rules.load_all()
            masker = SensitiveTextMasker(cfg, rules)
            sample = (
                "Participant : LEVALOIS Ronan et Fatima BEN DARWIN "
                "(fatima.bendarwin@exemple.fr)."
            )
            masked = masker.anonymize_text(sample)
            self.assertNotIn("LEVALOIS", masked)
            self.assertNotIn("DARWIN", masked)
            self.assertNotIn("fatima.bendarwin@exemple.fr", masked)
            self.assertIn("Ronan L.", masked)
            self.assertIn("Fatima B. D.", masked)


if __name__ == "__main__":
    unittest.main()
