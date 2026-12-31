# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'indexation parallèle et du bilan des archives e-mail."""

import os
import sys
import tempfile
import unittest

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache  # noqa: E402


class TestParallelEmailArchiveCache(unittest.TestCase):
    """Vérifie inspect_many_cached et la persistance du bilan sur vraies archives."""

    def test_inspect_many_cached_records_persistent_summary(self) -> None:
        """Indexe de vraies archives .mbox et .eml en parallèle avec bilan disque."""
        with tempfile.TemporaryDirectory() as ws_dir:
            os.makedirs(os.path.join(ws_dir, "audits"), exist_ok=True)
            mbox_p = os.path.join(ws_dir, "archive_2024.mbox")
            with open(mbox_p, "w", encoding="utf-8") as f_mb:
                f_mb.write(
                    "From jean@exemple.invalid Mon Jan 01 10:00:00 2024\n"
                    "From: Jean Dupont <jean@exemple.invalid>\n"
                    "To: Camille Martin <camille@exemple.invalid>\n"
                    "Subject: Premier envoi\n"
                    "Date: Mon, 1 Jan 2024 10:00:00 +0100\n\n"
                    "Contenu 1.\n\n"
                    "From camille@exemple.invalid Tue Jan 02 11:00:00 2024\n"
                    "From: Camille Martin <camille@exemple.invalid>\n"
                    "To: Jean Dupont <jean@exemple.invalid>\n"
                    "Subject: Re: Premier envoi\n"
                    "Date: Tue, 2 Jan 2024 11:00:00 +0100\n\n"
                    "Contenu 2.\n"
                )
            eml_p = os.path.join(ws_dir, "message_2025.eml")
            with open(eml_p, "w", encoding="utf-8") as f_em:
                f_em.write(
                    "From: Sophie Bernard <sophie@exemple.invalid>\n"
                    "To: Jean Dupont <jean@exemple.invalid>\n"
                    "Subject: Piece jointe\n"
                    "Date: Wed, 5 Feb 2025 09:30:00 +0100\n\n"
                    "Bonjour Jean.\n"
                )

            progress_msgs: list[str] = []
            EmailArchiveIndexCache.set_progress_callback(
                lambda m, _c=0, _t=0: progress_msgs.append(m)
            )
            try:
                res = EmailArchiveIndexCache.inspect_many_cached(
                    ws_dir, [mbox_p, eml_p]
                )
            finally:
                EmailArchiveIndexCache.set_progress_callback(None)

            self.assertEqual(len(res), 2)
            self.assertEqual(res[mbox_p]["total_messages"], 2)
            self.assertEqual(res[eml_p]["total_messages"], 1)
            self.assertIn("jean@exemple.invalid", res[mbox_p]["contacts"])
            self.assertTrue(
                any(
                    "archive" in m.lower() or "e-mail" in m.lower()
                    for m in progress_msgs
                )
            )
            summary = EmailArchiveIndexCache.get_last_scan_summary(ws_dir)
            self.assertIn("Archives analysées (2)", summary)
            self.assertIn("archive_2024.mbox (2 msgs)", summary)
            self.assertIn("message_2025.eml (1 msgs)", summary)


if __name__ == "__main__":
    unittest.main()
