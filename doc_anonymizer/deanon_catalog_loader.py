# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Catalogue consolidé des correspondances de désanonymisation."""

from collections import Counter
import os
import re
from typing import Dict, List, Set, Tuple
from doc_anonymizer.deanon_sources_loader import (
    load_catalog_rule_files,
    load_dates_and_locations_sources,
    load_document_references_sources,
    load_vault_entries,
)


class DeanonCatalogLoader:
    """
    Charge et consolide toutes les sources de correspondances pour la désanonymisation :
    coffre de réversibilité (deanon_vault.json), carnets de contacts, références de
    documents (source_files_mapping.json), dates et localités masquées.
    """

    def __init__(self, paths: Dict[str, str]) -> None:
        """Initialise les dictionnaires de votes et de candidats."""
        self.paths: Dict[str, str] = paths
        self._raw_alias_votes: Dict[str, Counter[str]] = {}
        self._alias_sources: Dict[Tuple[str, str], str] = {}
        self.alias_to_candidates: Dict[str, List[Tuple[str, str]]] = {}
        self.token_to_candidates: Dict[str, List[Tuple[str, str]]] = {}
        self.doc_ref_to_candidates: Dict[str, List[Tuple[str, str]]] = {}
        self.known_dates: List[str] = []
        self.known_locations: List[str] = []
        self.known_children_first_names: Dict[str, str] = {}
        self.all_known_people: Set[str] = set()
        self.all_known_surnames: Set[str] = set()

    @staticmethod
    def is_coordinate_value(val: str) -> bool:
        """Indique si la valeur est une adresse e-mail ou un numéro de téléphone."""
        s: str = val.strip()
        if not s or "@" in s:
            return True
        digits: str = re.sub(r"[\s.\-()+]", "", s)
        return len(digits) >= 6 and digits.isdigit()

    @classmethod
    def is_valid_person_alias(cls, alias: str) -> bool:
        """Vérifie qu'un alias correspond à une personne ou un préfixe technique."""
        clean: str = alias.strip()
        if len(clean) < 4 or cls.is_coordinate_value(clean):
            return False
        if clean.startswith(("EMAIL_", "TEL_", "Contact_", "AUTRE_", "PERSONNAGE_")):
            return True
        tokens: List[str] = [t for t in clean.split() if t]
        if len(tokens) < 2:
            return False
        return any(re.fullmatch(r"[A-ZÉÈÊËÀÂÄÎÏÔÖÙÛÜÇ]\.", t) for t in tokens)

    def register_token_candidate(
        self, key: str, real_val: str, source: str, prepend: bool = False
    ) -> None:
        """Enregistre une valeur réelle candidate pour un jeton masqué."""
        clean_k: str = key.strip()
        clean_v: str = real_val.strip()
        if not clean_k or not clean_v or clean_k.lower() == clean_v.lower():
            return
        bucket = self.token_to_candidates.setdefault(clean_k, [])
        if any(existing_v.lower() == clean_v.lower() for existing_v, _ in bucket):
            return
        if prepend:
            bucket.insert(0, (clean_v, source))
        else:
            bucket.append((clean_v, source))

    def register_doc_candidate(self, anon_ref: str, real_ref: str, source: str) -> None:
        """Enregistre une correspondance entre référence de lot et pièce source."""
        clean_k: str = anon_ref.strip()
        clean_v: str = real_ref.strip()
        if not clean_k or not clean_v or clean_k.lower() == clean_v.lower():
            return
        bucket = self.doc_ref_to_candidates.setdefault(clean_k.lower(), [])
        if any(existing_v.lower() == clean_v.lower() for existing_v, _ in bucket):
            return
        bucket.append((clean_v, source))

    def vote_person_candidate(
        self, alias: str, real_name: str, source: str, weight: int = 1
    ) -> None:
        """Ajoute un vote pondéré associant un alias à une identité nominative."""
        clean_a: str = alias.strip()
        clean_r: str = re.sub(r"\s*\([^)]*\)\s*$", "", real_name).strip()
        if not self.is_valid_person_alias(clean_a):
            return
        if self.is_coordinate_value(clean_r) or len(clean_r.split()) < 2:
            return
        if clean_a.lower() == clean_r.lower():
            return
        self.all_known_people.add(clean_r)
        parts: List[str] = clean_r.split()
        if len(parts[-1]) >= 2:
            self.all_known_surnames.add(parts[-1])
        votes = self._raw_alias_votes.setdefault(clean_a, Counter())
        votes[clean_r] += weight
        self._alias_sources.setdefault((clean_a, clean_r), source)
        first_n: str = next(iter(parts))
        if len(first_n) >= 3 and first_n[:1].isupper():
            self.known_children_first_names[first_n] = clean_r

    def register_date_candidate(self, raw_date: str, source: str) -> None:
        """Enregistre une date réelle candidate pour [DATE_MASQUEE]."""
        clean_d: str = raw_date.strip()
        if not clean_d:
            return
        if clean_d not in self.known_dates:
            self.known_dates.append(clean_d)
        self.register_token_candidate("[DATE_MASQUEE]", clean_d, source)
        m_fr = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.]((?:19|20)\d{2})", clean_d)
        m_iso = re.fullmatch(r"((?:19|20)\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})", clean_d)
        year_str: str = m_fr.group(3) if m_fr else (m_iso.group(1) if m_iso else "")
        if year_str:
            self.register_token_candidate(
                f"[JOUR_MOIS_MASQUES]/{year_str}", clean_d, source
            )

    def register_location_candidate(self, raw_loc: str, source: str) -> None:
        """Enregistre une localité candidate pour [LIEU_MASQUE]."""
        clean_l: str = raw_loc.strip()
        if len(clean_l) < 2:
            return
        if not any(
            existing.lower() == clean_l.lower() for existing in self.known_locations
        ):
            self.known_locations.append(clean_l)
        self.register_token_candidate("[LIEU_MASQUE]", clean_l, source)

    def _load_deanon_vault(self) -> None:
        """Délègue le chargement du coffre de réversibilité."""
        load_vault_entries(self)

    def _load_dates_and_locations(self) -> None:
        """Délègue le chargement des dates et lieux masqués."""
        load_dates_and_locations_sources(self)

    def _load_indexed_identities(self) -> Dict[str, str]:
        """Charge les identités complètes depuis indexed_contacts.txt."""
        coord_to_name: Dict[str, str] = {}
        ws_root: str = self.paths.get("workspace_root", "")
        candidates: List[str] = [
            os.path.join(
                ws_root, "output_contacts", ".intermediates", "indexed_contacts.txt"
            ),
            os.path.join(ws_root, "contacts", "indexed_contacts.txt"),
        ]
        for idx_p in candidates:
            if not idx_p or not os.path.isfile(idx_p):
                continue
            try:
                with open(idx_p, "r", encoding="utf-8", errors="ignore") as f_i:
                    for raw_ln in f_i:
                        ln: str = raw_ln.strip()
                        if not ln or ln.startswith("#") or "=" not in ln:
                            continue
                        left_c, right_n = [x.strip() for x in ln.split("=", 1)]
                        clean_n: str = re.sub(r"\s*\([^)]*\)\s*$", "", right_n).strip()
                        if (
                            left_c
                            and clean_n
                            and not self.is_coordinate_value(clean_n)
                            and len(clean_n.split()) >= 2
                        ):
                            coord_to_name[left_c.lower()] = clean_n
                            self.all_known_people.add(clean_n)
            except OSError:
                pass
        return coord_to_name

    def _load_document_references(self) -> None:
        """Délègue le chargement des références de pièces."""
        load_document_references_sources(self)

    def load_all(self) -> None:
        """Consolide toutes les sources et classe les candidats par votes."""
        coord_to_name: Dict[str, str] = self._load_indexed_identities()
        self._load_deanon_vault()
        self._load_document_references()
        self._load_dates_and_locations()
        load_catalog_rule_files(self, coord_to_name)
        for alias_k, votes in self._raw_alias_votes.items():
            ranked: List[Tuple[str, str]] = [
                (real_n, self._alias_sources.get((alias_k, real_n), "Contacts"))
                for real_n, _ in votes.most_common()
            ]
            if ranked:
                self.alias_to_candidates[alias_k] = ranked
