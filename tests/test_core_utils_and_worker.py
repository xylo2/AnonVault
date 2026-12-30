# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires pour SharedCoreUtils et le worker parallèle d'anonymisation."""

import os
import stat
import tempfile
import unittest
from common.core_utils import SharedCoreUtils
from doc_anonymizer.parallel_anon_worker import (
    init_anon_worker,
    process_transcription_in_worker,
)


class TestCoreUtilsAndWorker(unittest.TestCase):
    """Vérifie les primitives partagées et l'exécution isolée d'un worker."""

    def test_normalization_duration_and_config_resolution(self) -> None:
        """Valide accents, téléphones FR, e-mails +alias, durées et chemins."""
        self.assertEqual(SharedCoreUtils.normalize_token("  Éléonore! "), "eleonore")
        self.assertEqual(
            SharedCoreUtils.normalize_compact_text("  St-Jean   d'Angély!! "),
            "st-jean d'angely",
        )
        self.assertEqual(
            SharedCoreUtils.normalize_fr_phone("+33 6 12 34 56 78"), "0612345678"
        )
        self.assertEqual(
            SharedCoreUtils.normalize_fr_phone("0033798765432"), "0798765432"
        )
        self.assertEqual(SharedCoreUtils.normalize_identifier(""), "")
        self.assertEqual(
            SharedCoreUtils.normalize_identifier("Camille.Dupont+alias@Exemple.FR"),
            "camille.dupont@exemple.fr",
        )
        self.assertEqual(
            SharedCoreUtils.normalize_identifier("+33 6 11 22 33 44"), "0611223344"
        )
        self.assertEqual(SharedCoreUtils.format_duration(125.0), "2 min 5s")
        self.assertEqual(SharedCoreUtils.format_duration(3725.0), "1 h 02 min 5s")
        self.assertEqual(
            SharedCoreUtils.resolve_config_path("custom.ini", "/tmp/root"),
            os.path.normpath("/tmp/root/custom.ini"),
        )
        with tempfile.TemporaryDirectory() as tmp_d:
            dict_p: str = os.path.join(tmp_d, "mots.txt")
            with open(dict_p, "w", encoding="utf-8") as f_d:
                f_d.write("# Commentaire\nÉvrecy\n\n")
            self.assertEqual(SharedCoreUtils.load_first_names_set(dict_p), {"evrecy"})
            self.assertEqual(SharedCoreUtils.load_locations_set(dict_p), {"evrecy"})
            target_ro: str = os.path.join(tmp_d, "readonly.txt")
            SharedCoreUtils.atomic_write_text(target_ro, "v1")
            os.chmod(target_ro, stat.S_IREAD)
            SharedCoreUtils.atomic_write_text(target_ro, "v2")
            with open(target_ro, "r", encoding="utf-8") as f_r:
                self.assertEqual(f_r.read(), "v2")

    def test_parallel_anon_worker_masks_and_collects_vault_and_audit(self) -> None:
        """Vérifie le masquage, le coffre et l'audit dans un processus worker."""
        with tempfile.TemporaryDirectory() as tmp_d:
            ini_p: str = os.path.join(tmp_d, "config.ini")
            with open(ini_p, "w", encoding="utf-8") as f_i:
                f_i.write(
                    "[files]\nfirst_names_file = prenoms.txt\n"
                    "[paths]\nroot_dir = .\ncontacts_file = contacts.txt\n"
                )
            with open(os.path.join(tmp_d, "prenoms.txt"), "w", encoding="utf-8") as f_p:
                f_p.write("camille\nsophie\n")
            with open(
                os.path.join(tmp_d, "contacts.txt"), "w", encoding="utf-8"
            ) as f_c:
                f_c.write("Camille Dupont = Camille D.\n")
            txt_p: str = os.path.join(tmp_d, "piece.txt")
            with open(txt_p, "w", encoding="utf-8") as f_t:
                f_t.write(
                    "Camille Dupont (test1@exemple.invalid) et Sophie Delacroix.\n"
                )
            init_anon_worker(ini_p, manual_only=False)
            res = process_transcription_in_worker(txt_p)
            self.assertIsNotNone(res)
            assert res is not None
            _, _, anon_txt, _, stats, cands, vault_entries = res
            self.assertEqual(
                anon_txt,
                "Camille D. (EMAIL_001) et Sophie D.\n",
            )
            self.assertIsInstance(stats, dict)
            self.assertIsInstance(cands, list)
            self.assertTrue(any(tok == "EMAIL_001" for tok, _, _ in vault_entries))
            self.assertIsNone(
                process_transcription_in_worker(os.path.join(tmp_d, "absent.txt"))
            )
