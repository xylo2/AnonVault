# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des branches internes de text_utils, linked_sources et anonymizer."""

import os
import tempfile
import unittest
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.text_utils import DocumentTextUtils
from doc_anonymizer.workspace_manager import WorkspaceManager


class TestCoverageCoreInternals(unittest.TestCase):
    """Couvre les helpers restants de text_utils, linked_sources et anonymizer."""

    def test_text_utils_remaining_branches(self) -> None:
        """Exerce les utilitaires de noms de fichiers, périodes et règles."""
        self.assertEqual(
            DocumentTextUtils.sanitize_filename("a<b>:c/d.txt"), "a_b__c_d.txt"
        )
        self.assertEqual(
            DocumentTextUtils.period_from_timestamp(1700000000.0), "2023-11"
        )
        self.assertEqual(
            DocumentTextUtils.period_from_timestamp(-999999999999.0), "Date_Inconnue"
        )
        masked = DocumentTextUtils.mask_identifiers_in_filename(
            "mail_alice@exemple.invalid_0612345678.pdf",
            {"alice@exemple.invalid": "Alice L.", "0612345678": "Alice L."},
        )
        self.assertIn("Alice L.", masked)
        with tempfile.TemporaryDirectory() as tmpdir:
            rules_p = os.path.join(tmpdir, "rules.txt")
            with open(rules_p, "w", encoding="utf-8") as f_r:
                f_r.write("Camille Dupont = Camille D.\n0611223344 = Camille D.\n")
            mapping, aliases = DocumentTextUtils.load_filter_contacts(rules_p)
            self.assertIn("Camille D.", aliases)
            self.assertEqual(mapping.get("0611223344"), "Camille D.")

    def test_linked_sources_and_anonymization_runner_branches(self) -> None:
        """Vérifie add_links, remove_link, cache et finalisation d'anonymisation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_Links")
            paths = wm.resolve_workspace_paths(ini_p)
            ext_dir = os.path.join(tmpdir, "ext_docs")
            os.makedirs(ext_dir)
            ext_f = os.path.join(ext_dir, "piece_2026-03.txt")
            with open(ext_f, "w", encoding="utf-8") as f_e:
                f_e.write("Camille Dupont (06 11 22 33 44) habite à Paris.\n")

            mgr = LinkedSourcesManager(paths["workspace_root"])
            self.assertEqual(mgr.add_links([ext_f, ext_dir]), 1)
            files, missing = mgr.expand_linked_files(set())
            self.assertEqual(len(files), 1)
            self.assertEqual(missing, [])
            self.assertTrue(mgr.remove_link(ext_dir))

            cfg = PipelineConfig(ini_p)
            runner = DocumentAnonymizationRunner(cfg)
            runner.set_skipped_zips(["archive.zip"])
            self.assertTrue(runner.initialize())
            runner.run()


if __name__ == "__main__":
    unittest.main()
