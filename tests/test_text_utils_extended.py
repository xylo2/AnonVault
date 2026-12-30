# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests complémentaires pour DocumentTextUtils (HTML, VTT, XXE, périodes, mojibake)."""

import unittest
from doc_anonymizer.text_utils import DocumentTextUtils


class TestTextUtilsExtended(unittest.TestCase):
    """Couvre les méthodes utilitaires de normalisation et parsing de DocumentTextUtils."""

    def test_mojibake_and_cleaning(self) -> None:
        """Vérifie la réparation UTF-8/Latin-1 et le nettoyage des espaces."""
        self.assertEqual(
            DocumentTextUtils.repair_mojibake("CafÃ© crÃ¨me"), "Café crème"
        )
        raw = "Ligne 1\u00a0\u202f\r\n\r\n\r\n\r\nLigne 2  \n"
        self.assertEqual(
            DocumentTextUtils.clean_extracted_text(raw), "Ligne 1\n\n\nLigne 2"
        )

    def test_period_detection_variants(self) -> None:
        """Vérifie la détection de périodes AAAA-MM sous plusieurs formats."""
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Facture_2025-03-14.pdf"), "2025-03"
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Du 05/11/2024 au tribunal"),
            "2024-11",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("IMG_20230819_120000.jpg"),
            "2023-08",
        )
        self.assertEqual(
            DocumentTextUtils.detect_period_in_text("Audience de février 2026"),
            "2026-02",
        )
        self.assertIsNone(DocumentTextUtils.detect_period_in_text("Sans date"))

    def test_phones_sms_and_contact_pairs(self) -> None:
        """Vérifie la normalisation téléphone, découpage SMS et paires contact."""
        self.assertEqual(
            DocumentTextUtils.normalize_any_phone("0032 470 12 34 56"), "+32470123456"
        )
        addrs = DocumentTextUtils.split_sms_addresses(
            "0611223344; +33699887766, test@exemple.invalid"
        )
        self.assertEqual(addrs, ["0611223344", "0699887766", "test@exemple.invalid"])
        tgt, als, nid = DocumentTextUtils.resolve_contact_pair(
            "Camille D.", "camille@exemple.invalid"
        )
        self.assertEqual(tgt, "camille@exemple.invalid")
        self.assertEqual(als, "Camille D.")
        self.assertEqual(nid, "camille@exemple.invalid")

    def test_html_vtt_and_xxe_security(self) -> None:
        """Vérifie la conversion HTML Teams, le parsing VTT et le blocage XXE."""
        html_in = (
            '<p>Bonjour <at email="alice@exemple.invalid">Alice</at><br/>Réunion</p>'
        )
        plain = DocumentTextUtils.html_to_plain_text(html_in)
        self.assertIn("@Alice (alice@exemple.invalid)", plain)
        self.assertIn("Réunion", plain)

        vtt_in = (
            "WEBVTT\n\n"
            "1\n"
            "00:01:05.000 --> 00:01:10.000\n"
            "<v Utilisateur_A>Bonjour à tous</v>\n"
        )
        parsed_vtt = DocumentTextUtils.parse_teams_vtt_content(vtt_in)
        self.assertEqual(parsed_vtt, "[00:01:05] Utilisateur_A : Bonjour à tous")

        with self.assertRaises(ValueError):
            DocumentTextUtils.safe_parse_xml_fromstring("<!DOCTYPE foo><smses/>")


if __name__ == "__main__":
    unittest.main()
