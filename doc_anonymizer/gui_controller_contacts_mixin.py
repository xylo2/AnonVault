# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Méthodes contacts, SMS et messageries pour AnonymizerGuiController."""

import json
import os
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional

if TYPE_CHECKING:
    from doc_anonymizer.chat_filter_manager import ChatFilterManager
    from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
    from doc_anonymizer.sms_filter_manager import SmsFilterManager


class GuiControllerContactsMixin:
    """Fournit les opérations contacts, SMS et chats en import paresseux."""

    def resolve_workspace_paths(self, ini_path: str) -> Dict[str, str]:
        """Résout les chemins du dossier actif (implémenté par la sous-classe)."""
        raise NotImplementedError

    def _contact_importer(self, ini_path: str) -> "ContactCatalogImporter":
        """Instancie paresseusement ContactCatalogImporter."""
        from doc_anonymizer.contact_csv_importer import ContactCatalogImporter

        paths = self.resolve_workspace_paths(ini_path)
        return ContactCatalogImporter(paths, ini_path)

    def _sms_manager(self, ini_path: str) -> "SmsFilterManager":
        """Instancie paresseusement SmsFilterManager."""
        from doc_anonymizer.sms_filter_manager import SmsFilterManager

        paths = self.resolve_workspace_paths(ini_path)
        return SmsFilterManager(paths, self._contact_importer(ini_path))

    def _chat_manager(self, ini_path: str) -> "ChatFilterManager":
        """Instancie paresseusement ChatFilterManager."""
        from doc_anonymizer.chat_filter_manager import ChatFilterManager

        paths = self.resolve_workspace_paths(ini_path)
        return ChatFilterManager(paths, self._contact_importer(ini_path))

    def import_contacts_csv(self, ini_path: str, source_file: str) -> str:
        """Importe un carnet de contacts CSV ou vCard."""
        return self._contact_importer(ini_path).import_contact_file(source_file)

    def list_contact_csv_files(self, ini_path: str) -> List[str]:
        """Liste les carnets CSV/vCard importés."""
        return self._contact_importer(ini_path).list_contact_files()

    def load_contact_filter_items(self, ini_path: str) -> List[Dict[str, Any]]:
        """Charge les contacts à trier."""
        return self._contact_importer(ini_path).load_filter_items()

    def count_discovered_contacts(self, ini_path: str) -> int:
        """Retourne le nombre de contacts découverts du dossier."""
        items = self.load_contact_filter_items(ini_path)
        return sum(1 for it in items if it.get("is_discovered"))

    def save_contact_filter_selection(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> int:
        """Enregistre le tri des contacts."""
        return self._contact_importer(ini_path).save_filter_selection(items)

    @staticmethod
    def _rewrite_renamed_rule_file(
        rpath: str,
        old_name: str,
        clean_new: str,
        new_alias: str,
        old_alias: str,
        idents: List[str],
    ) -> None:
        """Met à jour les lignes d'un fichier de règles après renommage."""
        from doc_anonymizer.text_utils import DocumentTextUtils

        if not rpath or not os.path.isfile(rpath):
            return
        try:
            with open(rpath, "r", encoding="utf-8", errors="ignore") as f_in:
                raw_lines: List[str] = f_in.readlines()
            out_lines: List[str] = []
            changed: bool = False
            for raw_ln in raw_lines:
                ln: str = raw_ln.strip()
                if not ln or ln.startswith("#") or "=" not in ln:
                    out_lines.append(raw_ln)
                    continue
                lk, rv = [x.strip() for x in ln.split("=", 1)]
                if lk.lower() == old_name.lower():
                    out_lines.append(f"{clean_new} = {new_alias}\n")
                    changed = True
                elif lk in idents or rv == old_alias:
                    out_lines.append(f"{lk} = {new_alias}\n")
                    changed = True
                else:
                    out_lines.append(raw_ln)
            if changed:
                DocumentTextUtils.atomic_write_text(rpath, "".join(out_lines))
        except OSError:
            pass

    def rename_contact_item(
        self, ini_path: str, item: Dict[str, Any], new_name: str
    ) -> str:
        """Renomme un contact et met à jour son alias dans les règles."""
        from doc_anonymizer.contact_catalog_parser import build_person_initial_alias
        from doc_anonymizer.text_utils import DocumentTextUtils

        clean_new: str = new_name.strip()
        old_name: str = str(item.get("display_name") or "").strip()
        if not clean_new or clean_new == old_name:
            return old_name
        paths = self.resolve_workspace_paths(ini_path)
        c_dir: str = paths["contacts_dir"]
        new_alias: str = build_person_initial_alias("", "", fallback=clean_new)
        old_alias: str = str(item.get("alias") or "").strip()
        idents: List[str] = [
            str(x).strip() for x in item.get("identifiers", []) if str(x).strip()
        ]
        rule_files: List[str] = [
            paths["contacts_file"],
            paths.get("discovered_contacts_file")
            or os.path.join(c_dir, "discovered_email_contacts.txt"),
            paths.get("discovered_chats_file")
            or os.path.join(c_dir, "discovered_chat_contacts.txt"),
            paths["manual_contacts_file"],
        ]
        for rpath in rule_files:
            self._rewrite_renamed_rule_file(
                rpath, old_name, clean_new, new_alias, old_alias, idents
            )
        dec_path: str = os.path.join(c_dir, "contacts_decisions.json")
        if os.path.isfile(dec_path):
            try:
                with open(dec_path, "r", encoding="utf-8") as f_d:
                    decs = json.load(f_d)
                if isinstance(decs, dict) and old_name.lower() in decs:
                    decs[clean_new.lower()] = decs.pop(old_name.lower())
                    DocumentTextUtils.atomic_write_text(
                        dec_path, json.dumps(decs, ensure_ascii=False, indent=2)
                    )
            except (OSError, json.JSONDecodeError):
                pass
        return clean_new

    def export_clean_contacts_roster(
        self,
        ini_path: str,
        items: List[Dict[str, Any]],
        output_path: str,
        format_label: str,
        scope: str = "both",
        source_filter: str = "all",
    ) -> int:
        """Exporte un carnet de contacts nettoyé selon statut, source et format."""
        from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter

        return CleanContactsRosterExporter.export_to_file(
            ini_path,
            items,
            output_path,
            format_label,
            scope=scope,
            source_filter=source_filter,
        )

    def merge_contact_items(
        self,
        ini_path: str,
        selected_items: List[Dict[str, Any]],
        target_name: str,
        all_items: List[Dict[str, Any]],
    ) -> str:
        """Fusionne plusieurs contacts sous une identité unifiée."""
        from contact_normalizer.contact_grouping_service import ContactGroupingService

        svc = ContactGroupingService(self.resolve_workspace_paths(ini_path))
        return svc.merge_contact_items(selected_items, target_name, all_items)

    def split_contact_item(
        self, ini_path: str, item: Dict[str, Any], all_items: List[Dict[str, Any]]
    ) -> int:
        """Défusionne un contact multi-coordonnées en fiches distinctes."""
        from contact_normalizer.contact_grouping_service import ContactGroupingService

        svc = ContactGroupingService(self.resolve_workspace_paths(ini_path))
        return svc.split_contact_item(item, all_items)

    def assign_sms_phone_to_contact(
        self,
        ini_path: str,
        phone: str,
        target_contact: Dict[str, Any],
        all_items: List[Dict[str, Any]],
    ) -> str:
        """Rattache un numéro SMS à un contact existant."""
        from doc_anonymizer.sms_contact_linker import SmsContactLinker

        svc = SmsContactLinker(self.resolve_workspace_paths(ini_path))
        return svc.assign_phone_to_existing_contact(phone, target_contact, all_items)

    def create_contact_for_sms_phone(
        self, ini_path: str, phone: str, new_name: str
    ) -> str:
        """Crée un nouveau contact manuel pour un numéro SMS."""
        from doc_anonymizer.sms_contact_linker import SmsContactLinker

        svc = SmsContactLinker(self.resolve_workspace_paths(ini_path))
        return svc.create_contact_for_phone(phone, new_name)

    def list_sms_export_files(self, ini_path: str) -> List[str]:
        """Liste les fichiers XML SMS."""
        return self._sms_manager(ini_path).list_export_files()

    def load_sms_number_filter_items(
        self,
        ini_path: str,
        on_progress: Optional[Callable[..., None]] = None,
        on_slots: Optional[Callable[[Dict[int, str]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """Charge les numéros SMS détectés."""
        mgr = self._sms_manager(ini_path)
        if on_progress is None and on_slots is None:
            return mgr.load_number_filter_items()
        return mgr.load_number_filter_items(on_progress=on_progress, on_slots=on_slots)

    def save_sms_number_filter_selection(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> int:
        """Enregistre le filtrage SMS."""
        return self._sms_manager(ini_path).save_number_filter_selection(items)

    def list_chat_export_files(self, ini_path: str) -> List[str]:
        """Liste les exports de messageries."""
        return self._chat_manager(ini_path).list_export_files()

    def load_chat_conversation_filter_items(
        self, ini_path: str
    ) -> List[Dict[str, Any]]:
        """Charge les conversations détectées."""
        return self._chat_manager(ini_path).load_conversation_filter_items()

    def save_chat_conversation_filter_selection(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> int:
        """Enregistre le filtrage des conversations."""
        return self._chat_manager(ini_path).save_conversation_filter_selection(items)
