# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Façade métier légère (imports paresseux pour démarrage instantané)."""

import os
import sys
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional, Tuple
from doc_anonymizer.gui_ai_prompt_templates import AI_PROMPT_TEMPLATES
from doc_anonymizer.gui_controller_contacts_mixin import GuiControllerContactsMixin
from doc_anonymizer.gui_controller_deanon_mixin import GuiControllerDeanonMixin
from doc_anonymizer.workspace_manager import WorkspaceManager

if TYPE_CHECKING:
    from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
    from doc_anonymizer.linked_sources_manager import LinkedSourcesManager


class AnonymizerGuiController(
    GuiControllerContactsMixin,
    GuiControllerDeanonMixin,
):
    """Façade orchestrant dossiers, liens, contacts, SMS, chats et audit."""

    AI_PROMPT_TEMPLATES: List[Tuple[str, str]] = AI_PROMPT_TEMPLATES

    def __init__(self, root_dir: str) -> None:
        """Initialise le contrôleur sans charger les moteurs lourds."""
        self.root_dir: str = os.path.abspath(root_dir)
        self.ws_manager: WorkspaceManager = WorkspaceManager(self.root_dir)
        self.workspaces_base_dir: str = self.ws_manager.workspaces_base_dir
        self.contacts_script: str = os.path.join(self.root_dir, "run_contacts.py")
        self.main_script: str = os.path.join(self.root_dir, "run_documents.py")

    def list_workspaces(self) -> List[Tuple[str, str]]:
        """Liste les dossiers de travail existants."""
        return self.ws_manager.list_workspaces()

    def get_last_opened_workspace(self) -> str:
        """Retourne le dernier dossier ouvert."""
        return self.ws_manager.get_last_opened_workspace()

    def save_last_opened_workspace(self, ini_path: str) -> None:
        """Enregistre le dernier dossier ouvert."""
        self.ws_manager.save_last_opened_workspace(ini_path)

    def create_workspace(self, workspace_name: str) -> str:
        """Crée un nouveau dossier isolé."""
        return self.ws_manager.create_workspace(workspace_name)

    def resolve_workspace_paths(self, ini_path: str) -> Dict[str, str]:
        """Résout les chemins du dossier actif."""
        return self.ws_manager.resolve_workspace_paths(ini_path)

    def reset_workspace_processing(self, ini_path: str) -> int:
        """Purge transcriptions, lots et caches sans perdre les réglages."""
        from doc_anonymizer.workspace_reset_service import WorkspaceResetService

        paths = self.resolve_workspace_paths(ini_path)
        return WorkspaceResetService.reset_processing_outputs(paths)

    def _linked_manager(self, ini_path: str) -> "LinkedSourcesManager":
        """Instancie paresseusement LinkedSourcesManager."""
        from doc_anonymizer.linked_sources_manager import LinkedSourcesManager

        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        return LinkedSourcesManager(ws_root)

    def _duplicates_manager(self, ini_path: str) -> "DuplicateFilesManager":
        """Instancie paresseusement DuplicateFilesManager."""
        from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager

        return DuplicateFilesManager(self.resolve_workspace_paths(ini_path))

    def load_duplicate_file_items(
        self,
        ini_path: str,
        on_progress: Optional[Callable[..., None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """Charge les doublons détectés."""
        mgr = self._duplicates_manager(ini_path)
        if on_progress is None and on_slots is None:
            return mgr.find_duplicate_items()
        return mgr.find_duplicate_items(on_progress=on_progress, on_slots=on_slots)

    def save_duplicate_file_selection(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> Tuple[int, int]:
        """Enregistre la sélection des doublons."""
        return self._duplicates_manager(ini_path).save_selection(items)

    def list_linked_sources(self, ini_path: str) -> List[Dict[str, str]]:
        """Liste les références externes du dossier."""
        return self._linked_manager(ini_path).load_links()

    def inspect_storage_location(
        self, ini_path: str, target_path: str
    ) -> Tuple[bool, str]:
        """Classe l'emplacement de stockage (local ou externe)."""
        from doc_anonymizer.linked_sources_manager import LinkedSourcesManager

        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        return LinkedSourcesManager.classify_storage_location(target_path, ws_root)

    def register_or_copy_sources(
        self, ini_path: str, paths_list: List[str], copy_external: bool = False
    ) -> Tuple[int, int]:
        """Référence ou copie les fichiers sources sélectionnés."""
        from doc_anonymizer.linked_sources_manager import LinkedSourcesManager

        paths = self.resolve_workspace_paths(ini_path)
        mgr = self._linked_manager(ini_path)
        added_links = copied_local = 0
        for p in paths_list:
            is_ext, lbl = LinkedSourcesManager.classify_storage_location(
                p, paths["workspace_root"]
            )
            if is_ext and copy_external:
                copied_local += mgr.copy_paths_into_directory([p], paths["sources_dir"])
            else:
                added_links += mgr.add_links([p], storage_label=lbl)
        return added_links, copied_local

    def expand_linked_files(self, ini_path: str) -> Tuple[List[str], List[str]]:
        """Résout tous les fichiers référencés du dossier."""
        return self._linked_manager(ini_path).expand_linked_files(set())

    def remove_linked_source(self, ini_path: str, target_path: str) -> bool:
        """Retire une référence externe et purge ses contacts exclusifs."""
        removed: bool = self._linked_manager(ini_path).remove_link(target_path)
        if removed:
            self._contact_importer(ini_path).sync_active_catalog_sources()
        return removed

    def detect_zip_files(self, ini_path: str) -> List[str]:
        """Détecte les archives ZIP dans le dossier."""
        return self.ws_manager.detect_zip_files(ini_path)

    def ensure_manual_contacts_file(self, ini_path: str) -> str:
        """Initialise manual_contacts.txt si absent."""
        from tools.sync_contacts import ContactsSynchronizer

        manual_path: str = self.resolve_workspace_paths(ini_path)[
            "manual_contacts_file"
        ]
        ContactsSynchronizer.ensure_manual_contacts_file(manual_path)
        return manual_path

    def build_cli_command(self, ini_path: str, mode: str) -> List[str]:
        """Construit la ligne de commande CLI correspondant au mode."""
        abs_ini: str = os.path.abspath(ini_path)
        if mode == "contacts":
            return [sys.executable, self.contacts_script, "-c", abs_ini]
        cmd: List[str] = [sys.executable, self.main_script, "-c", abs_ini]
        if mode == "extract_only":
            cmd.append("--extract-only")
        elif mode == "anonymize_only":
            cmd.append("--anonymize-only")
        elif mode == "reset_anonymize_only":
            cmd.extend(["--anonymize-only", "--reset-results"])
        elif mode == "full_with_contacts":
            cmd.append("--with-contacts")
        return cmd

    def auto_organize_dropped_files(self, ini_path: str) -> Tuple[int, int]:
        """Trie automatiquement les fichiers déposés."""
        return self.ws_manager.auto_organize_dropped_files(ini_path)
