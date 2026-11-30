# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés supplémentaires pour dépasser 85 % de couverture globale."""

import io
import os
import shutil
import sys
import tempfile
import tkinter as tk
import unittest
from unittest.mock import MagicMock, patch

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer import gui_widgets as gw
import gui_anonymizer
import tools.run_tests_clip as rtc


class TestExtraCoverage86(unittest.TestCase):
    """Couvre run_tests_clip, gui_runner_mixin, gui_ingest_mixin et gui_widgets."""

    def test_run_tests_clip_execution_and_coverage_formatter(self) -> None:
        """Valide l'exécution complète de run_tests_clip.main sur un module léger."""
        with tempfile.TemporaryDirectory(prefix="test_rtc_main_") as tmp_d:
            rep_f: str = os.path.join(tmp_d, "report.txt")
            cov_f: str = os.path.join(tmp_d, "cov.txt")
            rc: int = rtc.main([
                "--module", "tests.test_cleanup_duplicate_dir",
                "--report-file", rep_f,
                "--coverage-file", cov_f,
                "--min-coverage", "0",
            ])
            self.assertEqual(rc, 0)
            self.assertTrue(os.path.isfile(rep_f))
            self.assertTrue(os.path.isfile(cov_f))

        fake_cov = MagicMock()
        fake_cov.report.return_value = 82.5
        pct, lines = rtc.format_coverage_details(fake_cov, 10)
        self.assertEqual(pct, 82.5)
        self.assertIn("COUVERTURE GLOBALE : 82.5% (10 tests unitaires)", lines[0])

    def test_gui_runner_worker_ingest_external_and_standard_widgets(self) -> None:
        """Valide le worker CLI GUI, l'ingestion externe et les widgets en mode standard."""
        tmp_root: str = tempfile.mkdtemp(prefix="test_gui_extra86_")
        os.makedirs(os.path.join(tmp_root, "data"), exist_ok=True)
        for fn in ("mots_exclus.txt", "prenoms.txt", "collisions_noms.txt", "villes_masquees.txt"):
            with open(os.path.join(tmp_root, "data", fn), "w", encoding="utf-8") as f_d:
                f_d.write("# Data\n")
        orig_root: str = gui_anonymizer.ROOT_DIR
        orig_sr: bool = gw.SCREEN_READER_MODE
        gui_anonymizer.ROOT_DIR = tmp_root
        try:
            gw.set_screen_reader_mode(False)
            app = gui_anonymizer.AnonymizerGuiApp()
            app.withdraw()
            app._sync_docs_tasks = True  # type: ignore[attr-defined]
        except tk.TclError as exc:
            gw.set_screen_reader_mode(orig_sr)
            gui_anonymizer.ROOT_DIR = orig_root
            shutil.rmtree(tmp_root, ignore_errors=True)
            self.skipTest(f"Environnement headless : {exc}")
        try:
            app.gate_new_name_var.set("Dossier_Extra_86")
            app._confirm_gate_and_workspace()

            with patch.object(app, "_open_path_in_os") as mock_open:
                app._open_sms_exports_folder()
                app._open_chat_exports_folder()
                self.assertEqual(mock_open.call_count, 2)

            ext_file: str = os.path.join(tmp_root, "piece_externe.txt")
            with open(ext_file, "w", encoding="utf-8") as f_e:
                f_e.write("Contenu externe\n")
            with patch.object(app.controller, "inspect_storage_location", return_value=(True, "Clé USB")), patch(
                "doc_anonymizer.gui_ingest_mixin.messagebox.askyesno", return_value=True
            ):
                app._ingest_selected_paths([ext_file])

            fake_proc = MagicMock()
            fake_proc.stdout = io.StringIO("[1/1] Extrait : piece_externe.txt\n")
            fake_proc.wait.return_value = 0
            with patch("doc_anonymizer.gui_runner_mixin.subprocess.Popen", return_value=fake_proc):
                app._run_cli_worker([[sys.executable, "-c", "pass"]], "extract_only", False)
                while app.tk.dooneevent(2):
                    pass
            self.assertEqual(app.active_page_key, "export")
        finally:
            try:
                app.destroy()
            except tk.TclError:
                pass
            gw.set_screen_reader_mode(orig_sr)
            gui_anonymizer.ROOT_DIR = orig_root
            shutil.rmtree(tmp_root, ignore_errors=True)

    def test_code_rules_and_deanon_file_io_edge_branches(self) -> None:
        """Couvre check_code_rules (audit + erreurs + auto-fix) et DeanonFileIO."""
        import docx
        from doc_anonymizer.deanon_catalog_loader import DeanonCatalogLoader
        from doc_anonymizer.deanon_file_io import DeanonFileIO
        import tools.check_code_rules as ccr

        self.assertEqual(ccr.main([]), 0)
        with tempfile.TemporaryDirectory(prefix="test_ccr_io_") as tmp_d:
            bad_py: str = os.path.join(tmp_d, "bad_mod.py")
            with open(bad_py, "w", encoding="utf-8") as f_b:
                f_b.write("def no_doc():\n    return 1\n")
            with patch.object(ccr, "iter_project_python_files", return_value=[bad_py]):
                self.assertEqual(ccr.main(["--fix-docstrings"]), 1)

            docx_p: str = os.path.join(tmp_d, "retour.docx")
            doc = docx.Document()
            doc.add_paragraph("Bonjour Camille D.")
            tbl = doc.add_table(rows=1, cols=1)
            tbl.cell(0, 0).text = "Marc L."
            doc.save(docx_p)

            out_d: str = os.path.join(tmp_d, "nom")
            rep_fn = lambda s, _p: s.replace("Camille D.", "Camille Dupont").replace("Marc L.", "Marc Lefevre")
            exp_docx: str = DeanonFileIO.export_deanonymized_file(docx_p, out_d, [], rep_fn)
            self.assertIn("Camille Dupont", DeanonFileIO.read_document_text(exp_docx))
            self.assertIn("Marc Lefevre", DeanonFileIO.read_document_text(exp_docx))

            loader = DeanonCatalogLoader({"workspace_root": tmp_d})
            loader.register_date_candidate("2015-06-14", "Test ISO")
            loader.register_location_candidate("Bourg-Beta", "Test Lieu")
            loader.vote_person_candidate("Camille D.", "Camille Dupont (Famille)", "Test", weight=3)
            self.assertIn("[JOUR_MOIS_MASQUES]/2015", loader.token_to_candidates)
            self.assertIn("Bourg-Beta", loader.known_locations)


if __name__ == "__main__":
    unittest.main()
