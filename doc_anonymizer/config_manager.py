# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Module de configuration centrale du pipeline AnonVault."""

import configparser
import os
from typing import Dict, List, Optional, Pattern, Set
from doc_anonymizer.config_options_loader import (
    load_anonymization_options,
    load_extraction_options,
)
from doc_anonymizer.config_paths_helper import (
    compile_custom_dates_pattern,
    load_domain_aliases_map,
    load_locations_with_extras,
    load_normalized_word_set,
    load_or_create_secret_salt,
    resolve_ini_path,
)


class PipelineConfig:
    """
    Centralise les paramètres du pipeline d'extraction et d'anonymisation
    lus depuis un fichier INI partagé.
    """

    DEFAULT_CONFIG_PATH: str = "config.ini"

    def __init__(self, config_path: str = DEFAULT_CONFIG_PATH) -> None:
        """Initialise et charge la configuration depuis le fichier INI."""
        self.config_path: str = os.path.abspath(config_path)
        self.base_dir: str = os.path.dirname(self.config_path) or os.getcwd()
        self._parser: configparser.ConfigParser = configparser.ConfigParser()
        if os.path.exists(self.config_path):
            self._parser.read(self.config_path, encoding="utf-8")
        self._init_file_paths()
        load_anonymization_options(self, self._parser)
        load_extraction_options(self, self._parser)
        self.secret_salt: str = self._load_or_create_salt()
        self.known_first_names: Set[str] = set()
        self.masked_locations: Set[str] = set()
        self.surname_collisions: Set[str] = set()
        self.excluded_words: Set[str] = set()
        self.domain_aliases: Dict[str, str] = {}
        self.load_external_lists()

    def _init_file_paths(self) -> None:
        """Initialise l'ensemble des chemins de dossiers et fichiers du pipeline."""
        self.root_dir: str = self._resolve_path("paths", "root_dir", ".")
        self.sources_dir: str = self._resolve_path(
            "paths", "sources_dir", "input_documents"
        )
        self.transcriptions_dir: str = self._resolve_path(
            "paths", "transcriptions_dir", "extracted_texts"
        )
        self.results_dir: str = self._resolve_path(
            "paths", "results_dir", "anonymized_results"
        )
        self.contacts_file: str = self._resolve_path(
            "paths", "contacts_file", "output_contacts/contacts.txt"
        )
        self.selected_extraction_contacts_file: str = self._resolve_path(
            "paths",
            "selected_extraction_contacts_file",
            "output_contacts/selected_extraction_contacts.txt",
        )
        self.indexed_contacts_file: str = self._resolve_path(
            "files",
            "output_file",
            "output_contacts/.intermediates/indexed_contacts.txt",
        )
        self.anonymized_contacts_file: str = self._resolve_path(
            "files",
            "anonymized_output_file",
            "output_contacts/.intermediates/anonymized_contacts.txt",
        )
        self.deduplicated_contacts_file: str = self._resolve_path(
            "files",
            "deduplicated_output_file",
            "output_contacts/.intermediates/deduplicated_contacts.txt",
        )
        self.surnames_contacts_file: str = self._resolve_path(
            "paths",
            "surnames_contacts_file",
            "output_contacts/.intermediates/contact_surnames.txt",
        )
        self.manual_contacts_file: str = self._resolve_path(
            "paths", "manual_contacts_file", "output_contacts/manual_contacts.txt"
        )
        self.discovered_contacts_file: str = self._resolve_path(
            "paths",
            "discovered_contacts_file",
            "output_contacts/discovered_email_contacts.txt",
        )
        self._init_audit_and_tracking_paths()

    def _init_audit_and_tracking_paths(self) -> None:
        """Initialise les chemins des lexiques, audits et états de reprise."""
        self.discovered_chats_file: str = self._resolve_path(
            "paths",
            "discovered_chats_file",
            "output_contacts/discovered_chat_contacts.txt",
        )
        self.all_sms_numbers_file: str = self._resolve_path(
            "paths", "all_sms_numbers_file", "audits/all_sms_numbers.txt"
        )
        self.all_emails_file: str = self._resolve_path(
            "paths", "all_emails_file", "audits/all_found_emails.txt"
        )
        self.audit_report_file: str = self._resolve_path(
            "paths", "audit_report_file", "audits/residual_names_audit.txt"
        )
        self.audit_copy_file: str = self._resolve_path(
            "paths", "audit_copy_file", "audits/residual_names_copy.txt"
        )
        self.extraction_report_file: str = self._resolve_path(
            "paths", "extraction_report_file", "audits/extraction_report.txt"
        )
        self.first_names_file: str = self._resolve_path(
            "files", "first_names_file", "data/prenoms.txt"
        )
        self.locations_file: str = self._resolve_path(
            "files", "locations_file", "data/villes_masquees.txt"
        )
        self.surname_collisions_file: str = self._resolve_path(
            "files", "surname_collisions_file", "data/collisions_noms.txt"
        )
        self.excluded_words_file: str = self._resolve_path(
            "files", "excluded_words_file", "data/mots_exclus.txt"
        )
        self.state_file: str = os.path.join(
            self.results_dir, ".anonymization_state.json"
        )
        self.resume_state_file: str = self.state_file
        self.extraction_state_file: str = os.path.join(
            self.transcriptions_dir, ".extraction_state.txt"
        )
        self.extraction_tracking_file: str = self.extraction_state_file
        self.sms_tracking_file: str = os.path.join(
            self.transcriptions_dir, ".sms_state.txt"
        )
        self.email_tracking_file: str = os.path.join(
            self.transcriptions_dir, ".email_state.txt"
        )

    def load_external_lists(self) -> None:
        """Recharge les dictionnaires externes et alias de domaines."""
        self.known_first_names = self._load_word_set(self.first_names_file)
        self.masked_locations = self._load_locations_set()
        self.surname_collisions = self._load_word_set(self.surname_collisions_file)
        self.excluded_words = self._load_word_set(self.excluded_words_file)
        self.domain_aliases = self._load_domain_aliases()

    def _resolve_path(self, section: str, key: str, default: str) -> str:
        """Délègue la résolution d'un chemin INI."""
        return resolve_ini_path(self._parser, self.base_dir, section, key, default)

    def _load_or_create_salt(self) -> str:
        """Délègue le chargement ou la création du sel cryptographique."""
        return load_or_create_secret_salt(self._parser, self.base_dir)

    @staticmethod
    def _load_word_set(file_path: str) -> Set[str]:
        """Délègue le chargement normalisé d'un fichier de mots."""
        return load_normalized_word_set(file_path)

    def _load_locations_set(self) -> Set[str]:
        """Délègue le chargement des communes masquées."""
        return load_locations_with_extras(self._parser, self.locations_file)

    def _load_domain_aliases(self) -> Dict[str, str]:
        """Délègue le chargement des alias de domaines."""
        return load_domain_aliases_map(self._parser)

    @staticmethod
    def _compile_custom_dates_pattern(dates_list: List[str]) -> Optional[Pattern[str]]:
        """Délègue la compilation regex des dates sensibles."""
        return compile_custom_dates_pattern(dates_list)
