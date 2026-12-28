# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'indexation parallèle et du bilan des archives e-mail."""

import os
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.doc_extractor_bridge import DocumentExtractor  # noqa: E402
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache  # noqa: E402


class TestParallelEmailArchiveCache(unittest.TestCase):
    """Vérifie inspect_many_cached et la persistance du bilan d'analyse."""

    def test_inspect_many_cached_records_persistent_summary(self) -> None:
        """Indexe plusieurs archives en parallèle et conserve le bilan."""
        with tempfile.TemporaryDirectory() as ws_dir:
            os.makedirs(os.path.join(ws_dir, "audits"), exist_ok=True)
            archives: list[str] = []
            for year in ("2024", "2025"):
                fp = os.path.join(ws_dir, f"backup_{year}.pst")
                with open(fp, "wb") as f_out:
                    f_out.write(b"pst-data")
                archives.append(fp)

            def _fake_inspect(
                path: str, on_progress=None
            ) -> dict:
                if callable(on_progress):
                    on_progress(0, -10)
                    time.sleep(0.01)
                    on_progress(10, 10)
                return {
                    "platform": "Email",
                    "contacts": {"jean@ex.fr": "Jean Dupont"},
                    "contact_counts": {"jean@ex.fr": 10},
                    "threads": [],
                    "total_messages": 10,
                }

            progress_msgs: list[str] = []
            EmailArchiveIndexCache.set_progress_callback(
                lambda m, _c=0, _t=0: progress_msgs.append(m)
            )
            try:
                with patch.object(
                    DocumentExtractor,
                    "inspect_email_archive",
                    side_effect=_fake_inspect,
                ):
                    res = EmailArchiveIndexCache.inspect_many_cached(ws_dir, archives)
            finally:
                EmailArchiveIndexCache.set_progress_callback(None)

        self.assertEqual(len(res), 2)
        self.assertTrue(any("Inventaire" in m for m in progress_msgs))
        summary = EmailArchiveIndexCache.get_last_scan_summary(ws_dir)
        self.assertIn("Archives analysées (2)", summary)
        self.assertIn("backup_2024.pst (10 msgs)", summary)
        self.assertIn("backup_2025.pst (10 msgs)", summary)


if __name__ == "__main__":
    unittest.main()
