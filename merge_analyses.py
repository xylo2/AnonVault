# -*- coding: utf-8 -*-
# Copyright (C) 2026 AnonVault Contributors
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <https://gnu.org>.

"""Fusionne les rapports d'analyse juridique et dédoublonne les patronymes."""

import argparse
import os
import re
import sys


def resolve_safe_path(base_dir, target_path):
    """Vérifie que le chemin cible reste dans le répertoire autorisé."""
    real_base = os.path.realpath(base_dir)
    real_target = os.path.realpath(target_path)
    if real_target != real_base:
        prefix = real_base + os.sep
        if not real_target.startswith(prefix):
            raise ValueError("Chemin hors périmètre autorisé : " + target_path)
    return real_target


def collect_markdown_files(input_dir):
    """Liste les fichiers Markdown d'un dossier triés par nom."""
    safe_dir = resolve_safe_path(input_dir, input_dir)
    if not os.path.isdir(safe_dir):
        raise FileNotFoundError("Dossier introuvable : " + safe_dir)
    found = list()
    for name in sorted(os.listdir(safe_dir)):
        if name.lower().endswith(".md"):
            full_path = os.path.join(safe_dir, name)
            if os.path.isfile(full_path):
                found.append(full_path)
    return found


def classify_format_pattern(snippet):
    """Identifie le type de format d'anonymisation défaillant."""
    if "<EMAIL_" in snippet or "@" in snippet:
        return "en-tete_ou_mention"
    if '"' in snippet or "{" in snippet:
        return "donnees_techniques_json"
    if snippet.isupper():
        return "majuscules_corps"
    return "casse_mixte_corps"
def normalize_surname(raw_name):
    """Normalise un nom de famille pour détecter les doublons."""
    cleaned = raw_name.strip().upper()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def extract_example_from_block(lines, start_idx):
    """Extrait l'exemple associé à une entrée de nom de famille."""
    current = lines.pop(start_idx)
    tick = chr(96)
    inline_parts = current.split(":", 1)
    if len(inline_parts) > 1:
        tail = inline_parts.pop().strip()
        if tail:
            return tail.replace(tick, "'")
    if start_idx < len(lines):
        next_line = lines.pop(start_idx).strip()
        if next_line.startswith(">"):
            return next_line.lstrip(">").strip().replace(tick, "'")
    return current.replace(tick, "'")


def parse_surnames_from_text(text, registry):
    """Analyse la section 2 d'un fichier pour extraire les noms uniques."""
    sec2_match = re.search(r"^##\s+2\..*$", text, flags=re.MULTILINE)
    if not sec2_match:
        return
    sec2_text = text[sec2_match.end():]
    lines = sec2_text.splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        match = re.match(r"^\*\s+\*\*(.+?)\*\*", line)
        if match:
            raw_name = match.group(1)
            norm_key = normalize_surname(raw_name)
            sample = extract_example_from_block(list(lines), idx)
            pattern = classify_format_pattern(sample)
            store_surname_case(registry, norm_key, raw_name, pattern, sample)
        idx += 1


def store_surname_case(registry, norm_key, raw_name, pattern, sample):
    """Enregistre un cas unique par nom et par type d'erreur."""
    if norm_key not in registry:
        registry[norm_key] = dict()
    cases = registry[norm_key]
    if pattern not in cases and len(cases) < 2:
        cases[pattern] = (raw_name, sample)
def extract_legal_subsections(text, buckets):
    """Répartit les contenus des sous-sections 1.1, 1.2 et 1.3."""
    sec1_match = re.search(r"^##\s+1\..*$", text, flags=re.MULTILINE)
    sec2_match = re.search(r"^##\s+2\..*$", text, flags=re.MULTILINE)
    if not sec1_match:
        return
    start = sec1_match.end()
    end = sec2_match.start() if sec2_match else len(text)
    body = text[start:end]
    parts = re.split(r"(^###\s+1\.[123]\..*$)", body, flags=re.MULTILINE)
    current_key = None
    for part in parts:
        header = part.strip()
        if header.startswith("### 1.1."):
            current_key = "1.1"
        elif header.startswith("### 1.2."):
            current_key = "1.2"
        elif header.startswith("### 1.3."):
            current_key = "1.3"
        elif current_key and header:
            buckets[current_key].append(header)


def format_surnames_section(registry):
    """Génère le Markdown dédoublonné de la section 2."""
    out = list()
    out.append("## 2. Répertoire unique des noms de famille non anonymisés")
    out.append("")
    for norm_key in sorted(registry.keys()):
        cases = registry[norm_key]
        items = list(cases.values())
        first_name, first_sample = next(iter(items))
        if len(items) == 1:
            line = "* **" + first_name + "** : '" + first_sample + "'"
            out.append(line)
        else:
            out.append("* **" + norm_key + "** (variantes de format) :")
            for variant_name, variant_sample in items:
                sub = "  * '" + variant_name + "' : '" + variant_sample + "'"
                out.append(sub)
    return "\n".join(out)
def build_consolidated_markdown(buckets, registry):
    """Assemble le rapport Markdown final avec l'avertissement d'en-tête."""
    lines = list()
    lines.append("# Analyse consolidée : Droit du travail et anonymisation")
    lines.append("")
    lines.append("> **Note importante :** Il manque les exports 151 à 160.")
    lines.append("")
    lines.append("## 1. Manquements potentiels au regard du droit du travail")
    lines.append("")
    lines.append("### 1.1. Manquements impactant directement Aurélie S.")
    lines.append("")
    lines.extend(buckets["1.1"])
    lines.append("")
    lines.append("### 1.2. Manquements impactant les autres salariés")
    lines.append("")
    lines.extend(buckets["1.2"])
    lines.append("")
    lines.append("### 1.3. Vérification concernant un éventuel délit d'entrave")
    lines.append("")
    lines.extend(buckets["1.3"])
    lines.append("")
    lines.append(format_surnames_section(registry))
    lines.append("")
    return "\n".join(lines)


def merge_directory(input_dir, output_file):
    """Lit tous les fichiers Markdown et écrit le résultat fusionné."""
    files = collect_markdown_files(input_dir)
    out_parent = os.path.dirname(os.path.abspath(output_file))
    safe_output = resolve_safe_path(out_parent, output_file)
    buckets = {"1.1": list(), "1.2": list(), "1.3": list()}
    registry = dict()
    for path in files:
        if os.path.realpath(path) == safe_output:
            continue
        with open(path, "r", encoding="utf-8") as handle:
            content = handle.read()
        extract_legal_subsections(content, buckets)
        parse_surnames_from_text(content, registry)
    final_md = build_consolidated_markdown(buckets, registry)
    with open(safe_output, "w", encoding="utf-8") as out_handle:
        out_handle.write(final_md)


def main():
    """Point d'entrée en ligne de commande."""
    parser = argparse.ArgumentParser(description="Fusionne les analyses MD.")
    parser.add_argument("input_dir", help="Dossier des fichiers sources")
    parser.add_argument("output_file", help="Chemin du fichier final")
    args = parser.parse_args()
    merge_directory(args.input_dir, args.output_file)


if __name__ == "__main__":
    main()
