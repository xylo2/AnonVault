# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

import os
import sys
import tempfile
import unittest

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from doc_anonymizer.anonymization_runner import DocumentAnonymizationRunner
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from doc_anonymizer.discovered_contacts_builder import DiscoveredEmailContactsBuilder
from doc_anonymizer.text_utils import DocumentTextUtils


class TestDocAnonymizer(unittest.TestCase):
    """Valide le masquage bout en bout via TextAnonymizer et les utilitaires documentaires."""

    def test_text_utils_periods_and_identifiers(self) -> None:
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Facture_2023-09-14_client.pdf"),
            "2023-09",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Ordonnance du 14/06/2013"),
            "2013-06",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Archive_20190822_note.txt"),
            "2019-08",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Courrier du 12 octobre 2022"),
            "2022-10",
        )
        self.assertEqual(
            DocumentTextUtils.split_sms_addresses(
                "+33600000001~0600000002+33600000003"
            ),
            ["0600000001", "0600000002", "0600000003"],
        )
        self.assertEqual(DocumentTextUtils.normalize_word("  Éléonore! "), "eleonore")
        self.assertEqual(
            DocumentTextUtils.repair_mojibake("RÃ©union avec lâ€™Ã©quipe"),
            "Réunion avec l'équipe",
        )
        self.assertEqual(
            DocumentTextUtils.sanitize_filename("facture:01/02*test?.pdf"),
            "facture_01_02_test_.pdf",
        )
        self.assertIsNone(
            DocumentTextUtils.REGEX_PHONE.search("Valeur 0.008219178 mesurée")
        )
        self.assertIsNotNone(
            DocumentTextUtils.REGEX_PHONE.search("Appeler au 06 12 34 56 78.")
        )
        self.assertTrue(DocumentTextUtils.is_contact_identifier("06 11 22 33 44"))
        self.assertFalse(DocumentTextUtils.is_contact_identifier("Jean Dupont"))
        self.assertEqual(
            DocumentTextUtils.resolve_contact_pair(
                "Jean.Dupont+tag@Exemple.fr", "Jean D."
            ),
            ("Jean.Dupont+tag@Exemple.fr", "Jean D.", "jean.dupont@exemple.fr"),
        )
        self.assertEqual(
            DocumentTextUtils.mask_identifiers_in_filename("jean@test.fr", {}),
            "EMAIL_MASQUE",
        )
        self.assertEqual(
            DocumentTextUtils.mask_identifiers_in_filename(
                "sms_0612345678", {"0612345678": "Jean_D"}
            ),
            "sms_Jean_D",
        )
        self.assertFalse(
            DiscoveredEmailContactsBuilder.is_valid_discoverable_email(
                "=====@://google.com"
            )
        )
        self.assertTrue(
            DiscoveredEmailContactsBuilder.is_valid_discoverable_email(
                "alice.martin@exemple-fictif.fr"
            )
        )
        self.assertTrue(ContactRulesLoader.is_one_edit_away("barriere", "barrere"))

    def test_anonymization_ocr_glued_and_auto_pairs(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test_doc_anon_") as tmp_dir:
            with open(os.path.join(tmp_dir, "prenoms.txt"), "w", encoding="utf-8") as f:
                f.write("jean\nevelyne\nalice\npaul\ncharlotte\nnadia\n")
            with open(
                os.path.join(tmp_dir, "villes_masquees.txt"), "w", encoding="utf-8"
            ) as f:
                f.write("caen\nsaint-jean-de-luz\n")
            with open(
                os.path.join(tmp_dir, "contacts.txt"), "w", encoding="utf-8"
            ) as f:
                f.write(
                    "Jean Dupont = Jean D.\nAlice Mercier = Alice M.\nJean De La Tour = Jean D. L. T.\nPaul Grand = Paul G.\n"
                )
            ini_path: str = os.path.join(tmp_dir, "config.ini")
            with open(ini_path, "w", encoding="utf-8") as f_ini:
                f_ini.write(
                    "[files]\nfirst_names_file = prenoms.txt\nlocations_file = villes_masquees.txt\n[paths]\nroot_dir = .\ncontacts_file = contacts.txt\nmanual_contacts_file = manual_contacts.txt\ndiscovered_contacts_file = discovered_email_contacts.txt\ndiscovered_chats_file = discovered_chat_contacts.txt\naudit_report_file = residual_names_audit.txt\naudit_copy_file = residual_names_copy.txt\n"
                )
            config = PipelineConfig(ini_path)
            config.masked_birth_dates = ["02/05/2013", "10/10/1980"]
            config.custom_birth_date_pattern = (
                PipelineConfig._compile_custom_dates_pattern(config.masked_birth_dates)
            )
            runner = DocumentAnonymizationRunner(config)
            doc_dir = os.path.join(tmp_dir, "extracted_texts", "2024-05", "Documents")
            os.makedirs(doc_dir, exist_ok=True)
            with open(
                os.path.join(doc_dir, "note_reunion.txt"), "w", encoding="utf-8"
            ) as f:
                f.write(
                    "Réunion avec Jean Dupont, Docteur Evelyne Marneau et Jean De La Tour.\nÉchanges avec Jean-Eudes Lemoine, Jean Eudes Mercier et Dr Jean Philippe Bernard.\nFamille Vasseur suivie par DrLAMOTTE, adresse RuedelaCabottiere.\nEn-tête OCR collé : MMEAlice Mercier habitant 12 bis avenue Victor Hugo\nDéplacement prévu à Caen et Saint-Jean-de-Luz, rendez-vous CHU Caen.\nEnfant : 02/05/2013, ISO 2013-05-02, ICS 20130502 et ddn 14/09/2015.\nMère née 10.10.1980, titre 123456789012 délivrée le 01/03/2020.\nVéhicule immatriculé AB-123-CD et ancien 1234 AB 75.\nCarte ************2922, commande n° P16048112, don de 140,00 €.\nVisio 832 1462 0148, passcode GihJ2Q.\nSaisieparCharlotte Lemaitre et audition de B. Nadia.\nDigicode : A1234 et dossier n° 2025-07-29-04.\nMRZ : IDFRADUPONT<<<<<<<<<<<<<<<<<<<8010104F3110145\nTexte courant à préserver : une grande fenêtre et un grand merci à Paul Grand.\nNIR:184117512345678 et IBAN FR76 3000 6000 0112 3456 7890 189.\n"
                )
            runner.run()
            with open(
                os.path.join(
                    tmp_dir, "anonymized_results", "batch_01", "anonymized_part_001.txt"
                ),
                "r",
                encoding="utf-8",
            ) as f:
                res_txt = f.read()
            for expected in (
                "Jean D.",
                "Docteur Evelyne M.",
                "Jean D. L. T.",
                "Jean-Eudes L.",
                "Jean Eudes M.",
                "Dr Jean P. B.",
                "Famille V.",
                "Dr L.",
                "MME Alice M.",
                "[ADRESSE_MASQUEE]",
                "[LIEU_MASQUE]",
                "[ETABLISSEMENT_LIEU_MASQUE]",
                "[DATE_MASQUEE]",
                "[JOUR_MOIS_MASQUES]/2015",
                "[ID_CNI_PERMIS_MASQUE]",
                "[DATE_TITRE_MASQUEE]",
                "[PLAQUE_IMMAT_MASQUEE]",
                "[REF_BANCAIRE_TX_MASQUEE]",
                "[ID_REUNION_MASQUE]",
                "Charlotte L.",
                "B. Nadia",
                "[CODE_ACCES_MASQUE]",
                "[REF_ADMIN_MASQUEE]",
                "[MRZ_IDENTITE_MASQUEE]",
                "une grande fenêtre",
                "un grand merci",
                "Paul G.",
                "[NUM_SECU_MASQUE]",
                "[IBAN_MASQUE]",
            ):
                self.assertIn(expected, res_txt)


if __name__ == "__main__":
    unittest.main()
