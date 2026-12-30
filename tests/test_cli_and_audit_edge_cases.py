# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests des cas limites CLI (run_documents, run_contacts), audit et filtrage."""

import os
import tempfile
import unittest
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.filtered_exports_builder import FilteredExportsBuilder
from doc_anonymizer.workspace_manager import WorkspaceManager
import run_documents


class TestCliAndAuditEdgeCases(unittest.TestCase):
    """Vérifie les modes CLI (--dry-run, --manual-only, --copy-unmasked) et l'audit."""

    def test_cli_dry_run_manual_only_and_audit_fallback_paths(self) -> None:
        """Exerce --complete-manual --dry-run, --manual-only, --copy-unmasked et l'audit."""
        with tempfile.TemporaryDirectory() as tmpdir:
            wm = WorkspaceManager(tmpdir)
            ini_p = wm.create_workspace("Affaire_CLI_Edges")
            paths = wm.resolve_workspace_paths(ini_p)

            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m:
                f_m.write("Valmont Jean = \n")
            rc_dry = run_documents.main(["-c", ini_p, "--complete-manual", "--dry-run"])
            self.assertEqual(rc_dry, 0)

            batch_d = os.path.join(paths["results_dir"], "batch_01")
            os.makedirs(batch_d, exist_ok=True)
            lot_f = os.path.join(batch_d, "anonymized_part_001.txt")
            with open(lot_f, "w", encoding="utf-8") as f_l:
                f_l.write("Texte avec SecretOrgXYZ.\n")
            with open(paths["manual_contacts_file"], "w", encoding="utf-8") as f_m2:
                f_m2.write("SecretOrgXYZ = ORG_01\n")
            rc_man = run_documents.main(["-c", ini_p, "--manual-only", "--allow-sleep"])
            self.assertEqual(rc_man, 0)
            with open(lot_f, "r", encoding="utf-8") as f_l2:
                self.assertIn("ORG_01", f_l2.read())

            missing_list = os.path.join(tmpdir, "missing_list.txt")
            with open(missing_list, "w", encoding="utf-8") as f_ml:
                f_ml.write("inexistant_piece.txt\n")
            rc_copy = run_documents.main(["-c", ini_p, "--copy-unmasked", missing_list])
            self.assertEqual(rc_copy, 1)

            tr_f = os.path.join(
                paths["transcriptions_dir"], "2026-03", "PDF", "note.txt"
            )
            os.makedirs(os.path.dirname(tr_f), exist_ok=True)
            with open(tr_f, "w", encoding="utf-8") as f_tr:
                f_tr.write("Contenu de preuve.")
            resolved = AuditReviewService.resolve_ai_cited_pieces_details(
                paths, "Voir extracted_texts/2026-03/PDF/note.txt"
            )
            self.assertEqual(len(resolved), 1)
            self.assertEqual(resolved[0]["status"], "Transcription seule")

            cfg = PipelineConfig(ini_p)
            self.assertEqual(FilteredExportsBuilder(cfg).regenerate_all(), [])


if __name__ == "__main__":
    unittest.main()
