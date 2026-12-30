# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des cas limites de PipelineConfig, LawyerDossierExporter et Extraction."""

import os
import tempfile
import unittest
import docx
from PIL import Image
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.dossier_exporter import LawyerDossierExporter
from doc_anonymizer.extraction_runner import DocumentExtractionRunner
from doc_anonymizer.filtered_exports_builder import FilteredExportsBuilder


class TestConfigAndDossierEdgeCases(unittest.TestCase):
    """Couvre les branches de configuration INI, d'export avocat et de filtrage."""

    def test_pipeline_config_custom_dates_salts_and_aliases(self) -> None:
        """Exerce _compile_custom_dates_pattern, _load_or_create_salt et _load_domain_aliases."""
        with tempfile.TemporaryDirectory() as tmpdir:
            ini_p = os.path.join(tmpdir, "config.ini")
            locs_p = os.path.join(tmpdir, "villes.txt")
            with open(locs_p, "w", encoding="utf-8") as f_l:
                f_l.write("# Commentaire\nCaen\n\n")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\n"
                    f"locations_file = {locs_p}\n"
                    "[paths]\n"
                    "root_dir = .\n"
                    "[anonymization]\n"
                    "secret_salt = mon_sel_personnalise_123\n"
                    "masked_birth_dates = 05/03/2014, 1988-11-22, invalide\n"
                    "[anonymizer]\n"
                    "extra_locations = Bayeux, Falaise\n"
                    "[domain_aliases]\n"
                    "mon-cabinet = Cabinet Médical\n"
                )
            cfg = PipelineConfig(ini_p)
            self.assertEqual(cfg.secret_salt, "mon_sel_personnalise_123")
            self.assertIn("caen", cfg.masked_locations)
            self.assertIn("bayeux", cfg.masked_locations)
            self.assertEqual(cfg.domain_aliases.get("mon-cabinet"), "Cabinet Médical")
            self.assertIsNotNone(cfg.custom_birth_date_pattern)
            assert cfg.custom_birth_date_pattern is not None
            self.assertIsNotNone(cfg.custom_birth_date_pattern.search("Né le 5/3/2014"))
            self.assertIsNotNone(cfg.custom_birth_date_pattern.search("Date 19881122"))

    def test_dossier_exporter_images_audio_and_filtered_exports_edges(self) -> None:
        """Exerce l'inclusion d'images/audios dans LawyerDossierExporter et FilteredExportsBuilder."""
        with tempfile.TemporaryDirectory() as tmpdir:
            src_d = os.path.join(tmpdir, "input_documents")
            tr_d = os.path.join(tmpdir, "extracted_texts")
            res_d = os.path.join(tmpdir, "anonymized_results")
            os.makedirs(src_d)
            os.makedirs(os.path.join(tr_d, "2026-01", "Images"))
            os.makedirs(os.path.join(tr_d, "2026-02", "Audio"))
            os.makedirs(res_d)

            img_p = os.path.join(src_d, "2026-01_scan.png")
            Image.new("RGB", (20, 20), color="white").save(img_p)
            with open(
                os.path.join(tr_d, "2026-01", "Images", "2026-01_scan.txt"),
                "w",
                encoding="utf-8",
            ) as f_it:
                f_it.write("Texte OCR extrait du scan.")

            aud_p = os.path.join(src_d, "2026-02_appel.mp3")
            with open(aud_p, "wb") as f_au:
                f_au.write(b"FAKE_MP3")
            with open(
                os.path.join(tr_d, "2026-02", "Audio", "2026-02_appel.txt"),
                "w",
                encoding="utf-8",
            ) as f_at:
                f_at.write("Transcription de l'appel.")

            exp_d = os.path.join(tmpdir, "pack_avocat")
            exporter = LawyerDossierExporter(
                results_dir=res_d,
                export_dir=exp_d,
                transcriptions_dir=tr_d,
                sources_dir=src_d,
                clean_metadata=False,
            )
            pieces = exporter.collect_anonymized_pieces()
            self.assertEqual(len(pieces), 2)
            cnt, out_dir = exporter.export_lawyer_pack()
            self.assertEqual(cnt, 2)
            doc = docx.Document(
                os.path.join(out_dir, "Recueil_Chronologique_Avocat.docx")
            )
            self.assertGreaterEqual(len(doc.tables), 1)

            ini_p = os.path.join(tmpdir, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[paths]\n"
                    f"sources_dir = {src_d}\n"
                    f"transcriptions_dir = {tr_d}\n"
                    f"results_dir = {res_d}\n"
                    f"contacts_file = {os.path.join(tmpdir, 'contacts.txt')}\n"
                )
            cfg = PipelineConfig(ini_p)
            ext_runner = DocumentExtractionRunner(cfg)
            ext_runner.enable_ocr = True
            ext_runner.enable_audio = True
            self.assertTrue(ext_runner.enable_ocr)
            self.assertTrue(ext_runner.enable_audio)
            self.assertEqual(ext_runner.collect_files(), [img_p, aud_p])
            self.assertTrue(
                FilteredExportsBuilder._is_identity_allowed("Alice", "", None, None)
            )


if __name__ == "__main__":
    unittest.main()
