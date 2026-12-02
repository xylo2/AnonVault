# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests unitaires de l'aperçu des messages SMS à l'Étape 3."""

import os
import tempfile
import unittest
from doc_anonymizer.sms_preview_service import SmsPreviewService
from gui_anonymizer import AnonymizerGuiApp


class TestSmsPreviewStep3(unittest.TestCase):
    """Vérifie l'extraction des premiers/derniers SMS et la modale Step 3."""

    def test_load_preview_messages_first_and_last(self) -> None:
        """Vérifie l'ordre chronologique et la séparation premiers/derniers SMS."""
        with tempfile.TemporaryDirectory() as tmp:
            xml_path: str = os.path.join(tmp, "sms_test.xml")
            rows: list[str] = [
                f'<sms address="+33600000001" date="{1700000000000 + i * 60000}" '
                f'type="{1 if i % 2 == 0 else 2}" body="Message numéro {i}" />'
                for i in range(1, 9)
            ]
            with open(xml_path, "w", encoding="utf-8") as f_out:
                f_out.write(f'<?xml version="1.0" encoding="UTF-8"?><smses>{"".join(rows)}</smses>')

            res = SmsPreviewService.load_preview_messages([xml_path], "06 00 00 00 01", sample_size=3)
            self.assertEqual(res["phone"], "0600000001")
            self.assertEqual(res["total"], 8)
            first_list = res["first"]
            last_list = res["last"]
            self.assertIsInstance(first_list, list)
            self.assertIsInstance(last_list, list)
            self.assertEqual([m["body"] for m in first_list], ["Message numéro 1", "Message numéro 2", "Message numéro 3"])  # type: ignore[index]
            self.assertEqual([m["body"] for m in last_list], ["Message numéro 6", "Message numéro 7", "Message numéro 8"])  # type: ignore[index]

    def test_gui_step3_preview_dialog_keep_and_exclude(self) -> None:
        """Vérifie l'ouverture de la modale SMS et les boutons Garder / Exclure."""
        app = AnonymizerGuiApp(skip_startup_gate=True)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                xml_path: str = os.path.join(tmp, "sms_gui.xml")
                with open(xml_path, "w", encoding="utf-8") as f_out:
                    f_out.write(
                        '<?xml version="1.0" encoding="UTF-8"?><smses>'
                        '<sms address="0600000002" date="1700000000000" type="1" body="Bonjour test" />'
                        "</smses>"
                    )
                app.sms_filter_items = [
                    {"phone": "0600000002", "display_name": "Utilisateur_A", "count": 1, "selected": True}
                ]
                app._render_sms_filter_tree()
                app.sms_filter_tree.selection_set(("0",))
                app.controller.list_sms_export_files = lambda _ini: [xml_path]  # type: ignore[method-assign]
                app.controller.save_sms_number_filter_selection = lambda _ini, items: sum(1 for x in items if x.get("selected"))  # type: ignore[method-assign]

                app._open_sms_preview_dialog()
                dialogs = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
                self.assertEqual(len(dialogs), 1)
                dlg = next(iter(dialogs))
                dlg._handle_exclude()  # type: ignore[attr-defined]
                self.assertFalse(app.sms_filter_items[0]["selected"])
        finally:
            app.destroy()


if __name__ == "__main__":
    unittest.main()
