# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés d'AuditAndStateManager et SystemSleepInhibitor."""

import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_rules_loader import ContactRulesLoader
from desktop_app_kit.power_manager import SystemSleepInhibitor


class TestAuditAndPowerCoverage(unittest.TestCase):
    """Couvre AuditAndStateManager et SystemSleepInhibitor."""

    def setUp(self) -> None:
        self.test_dir: str = tempfile.mkdtemp(prefix="test_audit_pow_")
        self.ini_path: str = os.path.join(self.test_dir, "config.ini")
        with open(self.ini_path, "w", encoding="utf-8") as f:
            f.write(
                "[files]\nfirst_names_file = prenoms.txt\n[paths]\nroot_dir = .\nresults_dir = res\ncontacts_file = contacts.txt\naudit_report_file = audit.txt\naudit_copy_file = copy.txt\n[anonymization]\nmin_audit_occurrences = 1\n"
            )
        with open(
            os.path.join(self.test_dir, "prenoms.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("jean\nsophie\nclaire\nrose\npierre\nmarc\naudrey\n")
        with open(
            os.path.join(self.test_dir, "contacts.txt"), "w", encoding="utf-8"
        ) as f:
            f.write("Jean Dupont = Jean D.\nSophie Martin = Sophie M.\n")
        self.config: PipelineConfig = PipelineConfig(self.ini_path)
        self.rules: ContactRulesLoader = ContactRulesLoader(self.config)
        self.rules.load_all()

    def tearDown(self) -> None:
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_audit_phonetic_fuzzy_and_false_positives_filtering(self) -> None:
        audit = AuditAndStateManager(self.config, self.rules)
        self.assertEqual(AuditAndStateManager._phonetic_french_key(""), "")
        self.assertEqual(
            AuditAndStateManager._phonetic_french_key("Dupont"),
            AuditAndStateManager._phonetic_french_key("Dubunt"),
        )
        self.assertFalse(audit._is_plausible_pair("Rose", "Blanche"))
        self.assertFalse(audit._is_plausible_pair("Saint-Martin-De", "Fontenay"))
        self.assertFalse(audit._is_plausible_pair("URSSAF", "CPAM"))
        for idx in range(5):
            audit.scan_residual_names(
                "Audrey Valmont et Dr Delacroix ici.\n", f"doc{idx}.txt"
            )
        audit.scan_residual_names("Claire Morvan.\n", "doc_extra.txt")
        self.assertGreaterEqual(audit.write_report(), 1)
        self.assertTrue(os.path.isfile(self.config.audit_report_file))
        audit.save()
        reloaded = AuditAndStateManager(self.config, self.rules)
        reloaded.load()
        self.assertTrue(os.path.isfile(self.config.resume_state_file))

    def test_power_manager_disabled_and_windows_error_path(self) -> None:
        with SystemSleepInhibitor(enabled=False) as d_inh:
            self.assertFalse(d_inh._win_active)
            self.assertIsNone(d_inh._linux_proc)
        with (
            patch.object(os, "name", "nt"),
            patch.object(
                SystemSleepInhibitor,
                "_apply_windows_state",
                side_effect=RuntimeError("err"),
            ),
        ):
            with SystemSleepInhibitor(enabled=True) as w_inh:
                self.assertFalse(w_inh._win_active)
                self.assertIsNone(w_inh._heartbeat_thread)

    def test_power_manager_linux_inhibit_path(self) -> None:
        events: list[str] = []

        class _DummyProc:
            def terminate(self) -> None:
                events.append("terminate")

            def wait(self, timeout: float = 0) -> int:
                events.append("wait")
                return 0

        fake_proc = _DummyProc()
        with (
            patch.object(os, "name", "posix"),
            patch.object(sys, "platform", "linux"),
            patch("shutil.which", return_value="/usr/bin/systemd-inhibit"),
            patch("subprocess.Popen", return_value=fake_proc),
        ):
            with SystemSleepInhibitor(enabled=True) as l_inh:
                self.assertEqual(l_inh._linux_proc, fake_proc)
            self.assertEqual(l_inh._linux_proc, None)
            self.assertEqual(events, ["terminate", "wait"])
            self.assertEqual(len(events), 2)
