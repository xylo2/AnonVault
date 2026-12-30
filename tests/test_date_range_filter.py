# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires du filtre chronologique global (plage Du ... au ...)."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.date_range_filter import DateRangeFilter
from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.gui_controller import AnonymizerGuiController
from doc_anonymizer.pipeline_runner import DocAnonymizerPipelineRunner
from doc_anonymizer.workspace_settings_dialog import WorkspaceSettingsManager


class TestDateRangeFilter(unittest.TestCase):
    """Vérifie DateRangeFilter et son application sur extraction, anonymisation et export."""

    def setUp(self) -> None:
        self.tmp_root: str = tempfile.mkdtemp(prefix="test_date_filter_")
        os.makedirs(os.path.join(self.tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(
                os.path.join(self.tmp_root, "data", fn), "w", encoding="utf-8"
            ) as f_d:
                f_d.write("# Data\n")
        with open(
            os.path.join(self.tmp_root, "data", "prenoms.txt"), "w", encoding="utf-8"
        ) as f_p:
            f_p.write("camille\nmarc\n")
        self.ctrl = AnonymizerGuiController(self.tmp_root)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_date_range_filter_parsing_and_bounds(self) -> None:
        """Vérifie le parsing FR/ISO/mois et la correspondance sur les périodes."""
        flt = DateRangeFilter("01/03/2024", "30/06/2024")
        self.assertTrue(flt.is_active)
        self.assertFalse(flt.matches_period("2024-02"))
        self.assertTrue(flt.matches_period("2024-03"))
        self.assertTrue(flt.matches_period("2024-05"))
        self.assertTrue(flt.matches_period("2024-06"))
        self.assertFalse(flt.matches_period("2024-07"))
        self.assertTrue(flt.matches_period("Date_Inconnue"))
        self.assertIsNone(DateRangeFilter.parse_bound_date("invalide"))

    def test_pipeline_and_dossier_exporter_respect_date_range(self) -> None:
        """Vérifie la persistance dans WorkspaceSettings et le filtrage de bout en bout."""
        ini_p: str = self.ctrl.create_workspace("Dossier_Filtre_Chrono")
        paths = self.ctrl.resolve_workspace_paths(ini_p)
        defaults = WorkspaceSettingsManager.load_settings(ini_p)
        WorkspaceSettingsManager.save_settings(
            ini_p,
            {
                **defaults,
                "enable_ocr": False,
                "enable_audio": False,
                "date_from": "01/04/2024",
                "date_to": "31/05/2024",
            },
        )
        reloaded = WorkspaceSettingsManager.load_settings(ini_p)
        self.assertEqual(
            (reloaded["date_from"], reloaded["date_to"]), ("01/04/2024", "31/05/2024")
        )

        for period_tag, label in (
            ("2024-02-15", "Piece hors plage fevrier"),
            ("2024-04-20", "Piece incluse avril"),
            ("2024-08-10", "Piece hors plage aout"),
        ):
            fp: str = os.path.join(paths["sources_dir"], f"{period_tag}_note.txt")
            with open(fp, "w", encoding="utf-8") as f_s:
                f_s.write(f"{label} de Camille Dupont.\n")

        cfg = PipelineConfig(ini_p)
        DocAnonymizerPipelineRunner(cfg, prevent_sleep=False).run_all()

        merged_lots: str = ""
        for rp, _, files in os.walk(paths["results_dir"]):
            for fn in sorted(files):
                if fn.endswith(".txt"):
                    with open(os.path.join(rp, fn), "r", encoding="utf-8") as f_r:
                        merged_lots += f_r.read() + "\n"
        self.assertIn("Piece incluse avril", merged_lots)
        self.assertNotIn("Piece hors plage fevrier", merged_lots)
        self.assertNotIn("Piece hors plage aout", merged_lots)

        exporter = LawyerDossierExporter(
            results_dir=paths["results_dir"],
            export_dir=os.path.join(paths["workspace_root"], "pack_avocat"),
            transcriptions_dir=paths["transcriptions_dir"],
            sources_dir=paths["sources_dir"],
            date_filter=cfg.date_filter,
        )
        pieces = exporter.collect_nominative_pieces()
        self.assertEqual(len(pieces), 1)
        self.assertEqual(pieces[0]["date"], "2024-04")
