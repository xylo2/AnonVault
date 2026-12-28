# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Enrichissement des contacts e-mail découverts (all_emails + archives mail)."""

import os
import re
from typing import Dict, List, Set, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.contact_catalog_parser import build_person_initial_alias
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.sibling_bootstrap import ensure_sibling_path
from doc_anonymizer.text_utils import DocumentTextUtils
from document_extractor.exchange_address_decoder import (
    is_exchange_technical_address,
    resolve_exchange_contact,
)

ensure_sibling_path("ContactsNormalizer")

from contact_normalizer.discovered_contacts_builder import (  # noqa: E402
    DiscoveredEmailContactsBuilder as _BaseEmailBuilder,
)


def _format_archive_display_alias(disp: str) -> str:
    """Formate 'NOM Prénom' ou 'Prénom NOM' en 'Prénom I.' sans fuite."""
    toks: List[str] = [t for t in re.split(r"[\s,]+", disp.strip()) if t]
    if len(toks) >= 2 and toks[0].isupper() and not toks[-1].isupper():
        first_part: str = toks[-1]
        last_inits: str = " ".join(f"{t[:1].upper()}." for t in toks[:-1])
        return f"{first_part} {last_inits}"
    return build_person_initial_alias("", "", fallback=disp)


class DiscoveredEmailContactsBuilder(_BaseEmailBuilder):
    """Étend l'indexation des e-mails découverts avec les noms des archives mail."""

    def _collect_archive_files(self) -> List[str]:
        """Liste les archives mail (.pst/.ost/.mbox/.eml/.msg) du dossier."""
        found: List[str] = []
        seen: Set[str] = set()
        src_dir: str = getattr(self.config, "sources_dir", "")
        if src_dir and os.path.isdir(src_dir):
            for root_p, _, files in os.walk(src_dir):
                for fn in sorted(files):
                    fp: str = os.path.normpath(os.path.join(root_p, fn))
                    if EmailArchiveIndexCache.is_email_archive(fp):
                        nk: str = os.path.normcase(fp)
                        if nk not in seen:
                            seen.add(nk)
                            found.append(fp)
        cfg_path: str = getattr(self.config, "config_path", "")
        ws_root: str = os.path.dirname(os.path.abspath(cfg_path)) if cfg_path else ""
        if ws_root:
            linked, _ = LinkedSourcesManager(ws_root).expand_linked_files(set())
            for fp in linked:
                if EmailArchiveIndexCache.is_email_archive(fp):
                    nk = os.path.normcase(fp)
                    if nk not in seen:
                        seen.add(nk)
                        found.append(fp)
        return found

    @staticmethod
    def _load_existing_rules_map(disc_file: str) -> Tuple[Dict[str, str], Set[str]]:
        """Charge les paires existantes et leurs clés normalisées."""
        existing: Dict[str, str] = {}
        known_norm: Set[str] = set()
        if not os.path.isfile(disc_file):
            return existing, known_norm
        with open(disc_file, "r", encoding="utf-8", errors="ignore") as f_in:
            for raw_ln in f_in:
                ln: str = raw_ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    lk, rv = [x.strip() for x in ln.split("=", 1)]
                    if lk and rv:
                        existing[lk] = rv
                        known_norm.add(SharedCoreUtils.normalize_compact_text(lk))
        return existing, known_norm

    @staticmethod
    def _inject_archive_contacts_map(
        contacts_map: object, existing: Dict[str, str], known_norm: Set[str]
    ) -> int:
        """Ajoute les couples e-mail/nom d'une archive dans existing."""
        if not isinstance(contacts_map, dict):
            return 0
        added: int = 0
        for raw_mail, raw_disp in sorted(contacts_map.items()):
            ex_mail, disp, is_ex = resolve_exchange_contact(
                str(raw_mail or ""), str(raw_disp or "")
            )
            norm_m: str = (
                ex_mail if is_ex else DocumentTextUtils.normalize_identifier(ex_mail)
            )
            if "@" not in norm_m or any(c.isdigit() for c in disp):
                continue
            if not is_ex and len(disp.split()) <= 1:
                continue
            if not disp:
                continue
            alias: str = _format_archive_display_alias(disp)
            if not alias or alias.startswith("Contact_"):
                continue
            if norm_m not in existing:
                existing[norm_m] = alias
                added += 1
            norm_d: str = SharedCoreUtils.normalize_compact_text(disp)
            if (
                norm_d
                and norm_d not in known_norm
                and not is_exchange_technical_address(disp)
            ):
                existing[disp] = alias
                known_norm.add(norm_d)
                added += 1
        return added

    def build_or_update(self) -> Tuple[int, int]:
        """Enrichit discovered_email_contacts.txt avec e-mails et noms d'archives."""
        added_base, total_base = super().build_or_update()
        disc_file: str = getattr(self.config, "discovered_contacts_file", "")
        cfg_path: str = getattr(self.config, "config_path", "")
        ws_root: str = os.path.dirname(os.path.abspath(cfg_path)) if cfg_path else ""
        archives: List[str] = self._collect_archive_files()
        if not disc_file or not ws_root or not archives:
            return added_base, total_base
        existing, known_norm = self._load_existing_rules_map(disc_file)
        added_arch: int = sum(
            self._inject_archive_contacts_map(
                meta.get("contacts"), existing, known_norm
            )
            for meta in EmailArchiveIndexCache.inspect_many_cached(
                ws_root, archives
            ).values()
        )
        if added_arch > 0:
            lines: List[str] = [
                "# CONTACTS DÉCOUVERTS DANS LES COURRIELS ET ARCHIVES\n\n",
                *(f"{k} = {existing[k]}\n" for k in sorted(existing, key=str.lower)),
            ]
            DocumentTextUtils.atomic_write_text(disc_file, "".join(lines))
        return added_base + added_arch, len(existing)
