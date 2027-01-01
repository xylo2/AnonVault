# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tests unitaires du Lot 8 ter : PIECE_XXX, compactage IA et Pack Avocat."""

import os
import tempfile
import unittest
from doc_anonymizer.ai_batch_compactor import (
    compact_documents_in_scope,
    compact_single_document,
)
from doc_anonymizer.ai_compactor_rules import simplify_recipient_list
from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.dossier_exporter import LawyerDossierExporter


class TestLot8TerCompactorAndPieces(unittest.TestCase):
    """Vérifie le compactage intelligent des lots IA et la déduplication Avocat."""

    def test_simplify_recipients_and_email_headers(self) -> None:
        """Condense les en-têtes sur une ligne avec Nom/Prénom uniquement."""
        raw_to = "Jean Dupont (Acoss) <EMAIL_01>, Marie Curie <marie@lab.fr>"
        self.assertEqual(simplify_recipient_list(raw_to), "Jean Dupont, Marie Curie")
        msg = (
            "De: Alice Martin (RH) <alice@ex.fr>\n"
            f"À: {raw_to}\n"
            "Date: 12/03/2025\n"
            "Objet: Re: Tr: Réunion projet\n\n"
            "Bonjour à tous.\n"
        )
        compacted = compact_single_document(msg)
        self.assertIn("[12/03/2025] | De: Alice Martin | À: Jean Dupont, Marie Curie", compacted)
        self.assertIn("Objet: Réunion projet", compacted)
        self.assertNotIn("EMAIL_01", compacted)
        self.assertNotIn("(Acoss)", compacted)
    def test_compactor_rules_signatures_legal_tech_and_history(self) -> None:
        """Vérifie purge RGPD, signatures récurrentes, lignes tech et historique."""
        parent = (
            "De: Paul Durand <paul@ex.fr>\n"
            "Objet: Point budget\n\n"
            "Voici les chiffres validés pour le trimestre en cours et la suite.\n"
            "Cordialement,\nPaul Durand\nDirecteur Financier\nDirection Générale\n"
        )
        tech_lines = "\n".join(f"LOG_ENTRY_{idx}: status=OK_200" for idx in range(18))
        reply = (
            "De: Claire Petit <claire@ex.fr>\n"
            "Objet: Re: Point budget\n\n"
            "ATTENTION : Ce message provient de l'extérieur.\n"
            "Merci Paul.\n"
            f"{tech_lines}\n"
            "Cordialement,\nPaul Durand\nDirecteur Financier\nDirection Générale\n\n"
            "Conformément au règlement (UE) 2016/679 protection des données.\n\n"
            "Le 12/03/2025 Paul a écrit :\n"
            "> Voici les chiffres validés pour le trimestre en cours et la suite.\n"
        )
        compacted_docs = compact_documents_in_scope(
            [("PIECE_001", parent), ("PIECE_002", reply)]
        )
        _, out_reply = compacted_docs[1]
        self.assertIn("[Mentions légales retirées]", out_reply)
        self.assertIn("Paul Durand [Signature condensée]", out_reply)
        self.assertIn("[... 8 lignes techniques masquées ...]", out_reply)
        self.assertIn("[Historique déjà présent dans le dossier]", out_reply)

    def test_ooo_viva_teams_and_duplicate_lines(self) -> None:
        """Condense absences, Viva Engage, encarts Teams et lignes répétées."""
        ooo = "Objet: Réponse automatique : Congés\n\nJe suis absent jusqu'au 20.\n"
        self.assertIn("Détails d'absence condensés", compact_single_document(ooo))
        viva = "Viva Engage\nJean a publié dans la communauté Info\nTitre\nExtrait\nAutre\n"
        self.assertIn(
            "Notification Viva Engage / Sondage condensée",
            compact_single_document(viva),
        )
        teams = (
            "Texte avant\nRejoindre la réunion Microsoft Teams\n"
            "ID de la réunion : 123 456\n\n"
            "Ligne identique\nLigne identique\nLigne identique\n"
        )
        res = compact_single_document(teams)
        self.assertIn("[Encart visioconférence Teams/Meet condensé]", res)
        self.assertIn("[Ligne répétée 3 fois]", res)
    def test_runner_piece_ids_and_lawyer_pack_dedup_scope(self) -> None:
        """Vérifie PIECE_001 dans les lots IA et la déduplication périmétrée Avocat."""
        with tempfile.TemporaryDirectory() as tmp:
            ws = os.path.join(tmp, "ws")
            trans_dir = os.path.join(ws, "extracted_texts", "2025-03", "Emails")
            os.makedirs(trans_dir, exist_ok=True)
            f1 = os.path.join(trans_dir, "msg1.txt")
            f2 = os.path.join(trans_dir, "msg2.txt")
            body1 = "Première note détaillée sur le dossier contentieux et ses annexes."
            with open(f1, "w", encoding="utf-8") as fh1:
                fh1.write(f"De: Alice\nObjet: Note\n\n{body1}\n")
            with open(f2, "w", encoding="utf-8") as fh2:
                fh2.write(
                    "De: Bob\nObjet: Re: Note\n\nRéponse courte.\n"
                    f"Le 10/03/2025 Alice a écrit :\n> {body1}\n"
                )
            ini_path = os.path.join(ws, "config.ini")
            with open(ini_path, "w", encoding="utf-8") as f_ini:
                f_ini.write(
                    "[paths]\nroot_dir = .\n"
                    "transcriptions_dir = extracted_texts\n"
                    "results_dir = results\n"
                )
            cfg = PipelineConfig(ini_path)
            os.makedirs(os.path.dirname(cfg.manual_contacts_file), exist_ok=True)
            with open(cfg.manual_contacts_file, "w", encoding="utf-8") as f_mc:
                f_mc.write("Alice = Personne_A\nBob = Personne_B\n")
            runner = DocumentAnonymizationRunner(cfg)
            runner.run()
            batch_file = os.path.join(
                cfg.results_dir, "batch_01", "anonymized_part_001.txt"
            )
            with open(batch_file, "r", encoding="utf-8") as f_b:
                batch_txt = f_b.read()
            self.assertIn("PIECE_001", batch_txt)
            self.assertIn("PIECE_002", batch_txt)
            self.assertNotIn("msg1.txt", batch_txt)

            exp_both = LawyerDossierExporter(
                cfg.results_dir,
                os.path.join(ws, "pack_both"),
                deduplicate_email_history=True,
            )
            pieces_both = exp_both.collect_nominative_pieces()
            self.assertIn(
                "[Historique déjà présent dans le dossier]", pieces_both[1]["contenu"]
            )

            exp_only_reply = LawyerDossierExporter(
                cfg.results_dir,
                os.path.join(ws, "pack_single"),
                selected_extracted_files={f2},
                deduplicate_email_history=True,
            )
            pieces_single = exp_only_reply.collect_nominative_pieces()
            self.assertIn(body1, pieces_single[0]["contenu"])

if __name__ == "__main__":
    unittest.main()
