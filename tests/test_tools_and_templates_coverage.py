# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Tests ciblés des outils CLI, modèles de requêtes et utilitaires de base."""

import importlib.util
import os
import tempfile
import unittest
from unittest.mock import patch
from common.core_utils import SharedCoreUtils
from doc_anonymizer.gui_ai_prompt_templates import AI_PROMPT_TEMPLATES
from doc_anonymizer.gui_page_titles import PAGE_TITLES

_PROJECT_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_local_tool(module_name: str):
    """Charge explicitement un module depuis AnonVault/tools/."""
    path: str = os.path.join(_PROJECT_ROOT, "tools", f"{module_name}.py")
    spec = importlib.util.spec_from_file_location(f"local_tools_{module_name}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestToolsAndTemplatesCoverage(unittest.TestCase):
    """Vérifie les scripts tools/*, constantes UI et utilitaires partagés."""

    def test_prompt_templates_and_page_titles(self) -> None:
        """Vérifie la structure des modèles de requêtes IA et titres de pages."""
        self.assertGreaterEqual(len(AI_PROMPT_TEMPLATES), 6)
        for title, prompt in AI_PROMPT_TEMPLATES:
            self.assertTrue(title.strip())
            self.assertIn("SOURCE TRANSCRIPTION", prompt)
        self.assertIn("gate", PAGE_TITLES)
        self.assertIn("chats", PAGE_TITLES)
        self.assertIn("dossier_builder", PAGE_TITLES)

    def test_fix_docs_and_svg_urls_complete_flow(self) -> None:
        """Vérifie la réparation SVG, Python, Markdown et le nettoyage temporaire."""
        fix_mod = _load_local_tool("fix_docs_and_svg_urls")
        with tempfile.TemporaryDirectory() as tmpdir:
            assets_d = os.path.join(tmpdir, "assets")
            doc_d = os.path.join(tmpdir, "doc_anonymizer")
            os.makedirs(assets_d)
            os.makedirs(doc_d)

            svg_p = os.path.join(assets_d, "anonvault_icon.svg")
            broken_ns = "http://" + "w3.org"
            with open(svg_p, "w", encoding="utf-8") as f_s:
                f_s.write(f'<svg xmlns="{broken_ns}"></svg>\n')

            py_p = os.path.join(doc_d, "comm_extractors.py")
            with open(py_p, "w", encoding="utf-8") as f_p:
                f_p.write('HOST = "://' + 'google.com"\n')

            md_p = os.path.join(tmpdir, "README.md")
            broken_md_url = "https://" + "google.com"
            with open(md_p, "w", encoding="utf-8") as f_m:
                f_m.write(f"[Google Contacts]({broken_md_url})\n")

            tmp_f = os.path.join(tmpdir, "iaexport")
            with open(tmp_f, "w", encoding="utf-8") as f_t:
                f_t.write("tmp\n")

            self.assertIn("assets/anonvault_icon.svg", fix_mod.fix_svg_namespace(tmpdir))
            self.assertIn("doc_anonymizer/comm_extractors.py", fix_mod.fix_chat_domain_in_python(tmpdir))
            self.assertIn("README.md", fix_mod.fix_markdown_docs(tmpdir))
            self.assertEqual(fix_mod.cleanup_temp_files(tmpdir), ["iaexport"])

            with patch.object(fix_mod, "ROOT_DIR", tmpdir):
                self.assertEqual(fix_mod.main(), 0)

    def test_run_tests_clip_parser_and_main(self) -> None:
        """Vérifie le parseur CLI de run_tests_clip et sa délégation."""
        clip_mod = _load_local_tool("run_tests_clip")
        parser = clip_mod.build_arg_parser()
        args = parser.parse_args(["--fix", "--min-coverage", "85", "--no-clipboard"])
        self.assertTrue(args.fix)
        self.assertEqual(args.min_coverage, 85.0)
        self.assertTrue(args.no_clipboard)
        with patch.object(clip_mod, "run_cli", return_value=0) as mock_run:
            rc = clip_mod.main(["--no-clipboard"])
            self.assertEqual(rc, 0)
            mock_run.assert_called_once()

    def test_generate_pdf_guide_markdown_to_pdf(self) -> None:
        """Vérifie la conversion complète Markdown -> HTML -> PDF paginé."""
        pdf_mod = _load_local_tool("generate_pdf_guide")
        with tempfile.TemporaryDirectory() as tmpdir:
            md_p = os.path.join(tmpdir, "guide.md")
            pdf_p = os.path.join(tmpdir, "guide.pdf")
            fence = chr(96) * 3
            md_content = (
                "# Titre Principal\n"
                "## Section 2\n"
                "### Sous-section\n"
                "#### Détail\n"
                "> Citation importante\n"
                "- Élément **gras** et *italique* et `code`\n"
                "1. Première étape avec [Lien](https://exemple.invalid)\n"
                "---\n"
                f"{fence}python\nprint('ok')\n{fence}\n"
            )
            with open(md_p, "w", encoding="utf-8") as f_md:
                f_md.write(md_content)
            pdf_mod.MarkdownPdfConverter.convert(md_p, pdf_p, "Guide Test")
            self.assertTrue(os.path.isfile(pdf_p))
            self.assertGreater(os.path.getsize(pdf_p), 500)

    def test_core_utils_formatting_and_files(self) -> None:
        """Vérifie les helpers de SharedCoreUtils (téléphones, e-mails, durées, écriture)."""
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("+33 6 12 34 56 78"), "0612345678")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("0033612345678"), "0612345678")
        self.assertEqual(SharedCoreUtils.normalize_fr_phone("invalide"), "")
        self.assertEqual(
            SharedCoreUtils.normalize_email_alias("User+tag@Exemple.Invalid"),
            "user@exemple.invalid",
        )
        self.assertEqual(SharedCoreUtils.normalize_identifier("06.12.34.56.78"), "0612345678")
        self.assertEqual(SharedCoreUtils.format_duration(45.2), "45.2s")
        self.assertEqual(SharedCoreUtils.format_duration(125.0), "2 min 5s")
        self.assertEqual(SharedCoreUtils.format_duration(3665.0), "1 h 01 min 5s")
        with tempfile.TemporaryDirectory() as tmpdir:
            target = os.path.join(tmpdir, "sub", "out.txt")
            SharedCoreUtils.atomic_write_text(target, "contenu test")
            with open(target, "r", encoding="utf-8") as f_in:
                self.assertEqual(f_in.read(), "contenu test")


if __name__ == "__main__":
    unittest.main()
