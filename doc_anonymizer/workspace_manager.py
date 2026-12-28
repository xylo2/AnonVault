# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestion de l'isolation des dossiers d'affaires et de leurs config.ini."""

import configparser
import json
import os
import re
from typing import Any, Dict, List, Tuple
from doc_anonymizer import config_manager as _cfg_mod
from doc_anonymizer.workspace_ini_builder import (
    build_workspace_paths_dict,
    ensure_isolated_contacts_ini,
    scaffold_workspace_tree,
    write_initial_workspace_ini,
)
from doc_anonymizer.workspace_step1_scanner import WorkspaceStep1Scanner

DEFAULT_WORKSPACES_BASE_DIR: str = getattr(
    _cfg_mod, "DEFAULT_WORKSPACES_BASE_DIR", "dossiers"
)


class WorkspaceManager:
    """
    Gère l'isolation des espaces de travail (dossiers/<nom>/), la résolution des
    chemins INI et délègue le tri de l'étape 1 à WorkspaceStep1Scanner.
    """

    def __init__(self, root_dir: str) -> None:
        """Initialise le gestionnaire avec le répertoire racine du projet."""
        self.root_dir: str = os.path.abspath(root_dir)
        self.workspaces_base_dir: str = os.path.join(
            self.root_dir, DEFAULT_WORKSPACES_BASE_DIR
        )
        self._last_ws_state_file: str = os.path.join(
            self.workspaces_base_dir, ".last_workspace.json"
        )

    def get_last_opened_workspace(self) -> str:
        """Retourne le chemin absolu du dernier config.ini ouvert s'il existe."""
        if not os.path.isfile(self._last_ws_state_file):
            return ""
        try:
            with open(self._last_ws_state_file, "r", encoding="utf-8") as f_in:
                payload = json.load(f_in)
            if isinstance(payload, dict):
                ini_p: str = str(payload.get("last_ini_path") or "").strip()
                if ini_p and os.path.isfile(ini_p):
                    return os.path.abspath(ini_p)
        except (OSError, json.JSONDecodeError):
            pass
        return ""

    def save_last_opened_workspace(self, ini_path: str) -> None:
        """Mémorise le dernier dossier ouvert pour le proposer au démarrage."""
        if not ini_path:
            return
        abs_ini: str = os.path.abspath(ini_path)
        if not os.path.isfile(abs_ini):
            return
        try:
            os.makedirs(self.workspaces_base_dir, exist_ok=True)
            with open(self._last_ws_state_file, "w", encoding="utf-8") as f_out:
                json.dump(
                    {
                        "last_ini_path": abs_ini,
                        "workspace_name": os.path.basename(os.path.dirname(abs_ini)),
                    },
                    f_out,
                    ensure_ascii=False,
                    indent=2,
                )
        except OSError:
            pass

    def list_workspaces(self) -> List[Tuple[str, str]]:
        """Liste les dossiers isolés valides sous dossiers/<nom>/config.ini."""
        results: List[Tuple[str, str]] = []
        if not os.path.isdir(self.workspaces_base_dir):
            return results
        for entry in sorted(os.listdir(self.workspaces_base_dir)):
            ws_dir: str = os.path.join(self.workspaces_base_dir, entry)
            ini_path: str = os.path.join(ws_dir, "config.ini")
            if os.path.isdir(ws_dir) and os.path.isfile(ini_path):
                results.append((entry, os.path.abspath(ini_path)))
        return results

    def create_workspace(self, workspace_name: str) -> str:
        """Crée l'arborescence isolée et génère le config.ini d'une nouvelle affaire."""
        clean_name: str = re.sub(r'[<>:"/\\|?*]+', "_", workspace_name.strip()).strip(
            ". "
        )
        if not clean_name:
            raise ValueError("Veuillez saisir un nom de dossier valide.")
        ws_dir: str = os.path.abspath(
            os.path.join(self.workspaces_base_dir, clean_name)
        )
        ini_path: str = os.path.join(ws_dir, "config.ini")
        if os.path.exists(ini_path):
            raise ValueError(f"Le dossier « {clean_name} » existe déjà.")
        shared_data, ws_locations = scaffold_workspace_tree(ws_dir, self.root_dir)
        write_initial_workspace_ini(ini_path, ws_dir, shared_data, ws_locations)
        self.save_last_opened_workspace(ini_path)
        return ini_path

    @classmethod
    def _ensure_contacts_ini_keys(
        cls, abs_ini: str, ws_dir: str, cfg: configparser.ConfigParser
    ) -> None:
        """Délègue la vérification d'isolation des clés contacts dans config.ini."""
        ensure_isolated_contacts_ini(abs_ini, ws_dir, cfg)

    @classmethod
    def resolve_workspace_paths(cls, ini_path: str) -> Dict[str, str]:
        """Résout et normalise l'ensemble des chemins d'un espace de travail."""
        abs_ini: str = os.path.abspath(ini_path)
        ws_dir: str = os.path.dirname(abs_ini)
        cfg = configparser.ConfigParser()
        cfg.read(abs_ini, encoding="utf-8")
        cls._ensure_contacts_ini_keys(abs_ini, ws_dir, cfg)
        return build_workspace_paths_dict(ws_dir, cfg)

    def detect_zip_files(self, ini_path: str) -> List[str]:
        """Liste les archives .zip détectées dans l'espace de travail."""
        return WorkspaceStep1Scanner.detect_zip_files(
            self.resolve_workspace_paths(ini_path)
        )

    @staticmethod
    def compute_sources_signature(paths: Dict[str, str]) -> str:
        """Calcule l'empreinte des pièces déposées et des liens."""
        return WorkspaceStep1Scanner.compute_sources_signature(paths)

    def scan_workspace_step1(
        self, ini_path: str, force: bool = False
    ) -> Tuple[int, int, List[Dict[str, Any]]]:
        """Trie les dépôts de l'étape 1 et détecte les doublons."""
        return WorkspaceStep1Scanner.scan_workspace_step1(
            ini_path, self.resolve_workspace_paths(ini_path), force=force
        )

    def auto_organize_dropped_files(
        self, ini_path: str, force: bool = False
    ) -> Tuple[int, int]:
        """Trie automatiquement les carnets, SMS et chats déposés."""
        moved_c, moved_s, _ = self.scan_workspace_step1(ini_path, force=force)
        return moved_c, moved_s
