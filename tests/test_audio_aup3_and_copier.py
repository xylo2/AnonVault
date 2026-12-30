# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests métier pour la transcription audio/Audacity .aup3 et la copie nominative."""

import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import MagicMock

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.comm_extractors import CommunicationExtractor
from doc_anonymizer.config_manager import PipelineConfig
from tools.copy_unmasked_transcriptions import UnmaskedTranscriptionCopier


class TestAudioAup3AndUnmaskedCopier(unittest.TestCase):
    """Vérifie l'extraction audio/aup3 et l'analyse de listes pour copie nominative."""

    def setUp(self) -> None:
        self.tmp_dir: str = tempfile.mkdtemp(prefix="test_aud_cop_")
        self.ini_path: str = os.path.join(self.tmp_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f_ini:
            f_ini.write(
                "[paths]\nroot_dir = .\nsources_dir = src\n"
                "transcriptions_dir = extracted\nresults_dir = results\n"
                "[extraction]\nenable_ocr = false\nenable_audio = true\n"
            )
        self.config: PipelineConfig = PipelineConfig(self.ini_path)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_extract_audio_and_audacity_aup3_project(self) -> None:
        """Vérifie le horodatage audio et la lecture SQLite d'un projet .aup3."""
        comm_ext = CommunicationExtractor(config=self.config)
        fake_seg = MagicMock(start=65.0, text="Bonjour Camille Dupont, test vocal.")
        fake_model = MagicMock()
        fake_model.transcribe.return_value = ([fake_seg], None)
        comm_ext._whisper_model = fake_model

        mp3_p: str = os.path.join(self.tmp_dir, "appel_0600000001.mp3")
        with open(mp3_p, "wb") as f_mp3:
            f_mp3.write(b"FAKE_MP3")
        audio_txt, err_a = comm_ext.extract_audio(mp3_p)
        self.assertIsNone(err_a)
        assert audio_txt is not None
        self.assertIn("[01:05] Bonjour Camille Dupont", audio_txt)

        aup3_p: str = os.path.join(self.tmp_dir, "montage.aup3")
        conn = sqlite3.connect(aup3_p)
        conn.execute(
            "CREATE TABLE sampleblocks (blockid INTEGER PRIMARY KEY, samples BLOB)"
        )
        conn.execute(
            "INSERT INTO sampleblocks VALUES (1, ?)", (b"\x00\x00\x80\x3f" * 80,)
        )
        conn.commit()
        conn.close()
        aup3_txt, err_u = comm_ext.extract_audacity_aup3(aup3_p)
        self.assertIsNone(err_u)
        assert aup3_txt is not None
        self.assertIn("AUDIO : montage.aup3", aup3_txt)

    def test_unmasked_copier_parses_markdown_targets_and_reports_missing(self) -> None:
        """Vérifie l'extraction des chemins depuis une liste IA et le comptage absents."""
        list_md: str = os.path.join(self.tmp_dir, "liste_ia.md")
        with open(list_md, "w", encoding="utf-8") as f_md:
            f_md.write(
                "// Ignoré\n# SOURCE TRANSCRIPTION : 2024-05/Documents/p1.txt\n"
                "- `2024-06/Emails/m2.txt`\n* Chats/c3.txt\n"
            )
        copier = UnmaskedTranscriptionCopier(
            config=self.config, output_dir=os.path.join(self.tmp_dir, "copies")
        )
        targets = copier.extract_targets_from_list_file(list_md)
        self.assertEqual(
            targets,
            ["2024-05/Documents/p1.txt", "2024-06/Emails/m2.txt", "Chats/c3.txt"],
        )
        self.assertEqual(copier.copy_from_targets(targets), (0, 3))
