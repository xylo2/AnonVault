# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_controller.py."""
import json
import os
import sys
from typing import Any, Dict, List, Optional, Set, Tuple
from doc_anonymizer.audit_review_service import AuditReviewService
from doc_anonymizer.chat_filter_manager import ChatFilterManager
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.contact_catalog_parser import build_person_initial_alias
from doc_anonymizer.contact_csv_importer import ContactCatalogImporter
from doc_anonymizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.deanonymizer import DocumentDeanonymizer
from doc_anonymizer.duplicate_files_manager import DuplicateFilesManager
from doc_anonymizer.linked_sources_manager import LinkedSourcesManager
from doc_anonymizer.pdf_visual_redactor import PdfVisualRedactor
from doc_anonymizer.sms_contact_linker import SmsContactLinker
from doc_anonymizer.sms_filter_manager import SmsFilterManager
from doc_anonymizer.text_utils import DocumentTextUtils
from doc_anonymizer.workspace_manager import WorkspaceManager
from doc_anonymizer.workspace_reset_service import WorkspaceResetService


class AnonymizerGuiController:
    """Façade orchestrant dossiers, liens, contacts, SMS, chats, doublons et audit."""

    AI_PROMPT_TEMPLATES: List[Tuple[str, str]] = [
        (
            "1. Dossier AnonVault / MDPH / Santé (chronologie & retentissement)",
            "Tu es un assistant spécialisé en droit médico-social (MDPH, handicap, santé).\n"
            "Analyse les pièces anonymisées ci-dessous et fournis :\n"
            "1) Une frise chronologique détaillée des faits médicaux, bilans et suivis.\n"
            "2) Les difficultés fonctionnelles et besoins de compensation mis en évidence.\n"
            "3) Les incohérences ou pièces manquantes à compléter.\n"
            "4) En conclusion, la liste exacte des fichiers sources utiles (# SOURCE TRANSCRIPTION : ...).",
        ),
        (
            "2. Prud'hommes / Droit du travail (faits, alertes & manquements)",
            "Tu es un assistant spécialisé en droit du travail français.\n"
            "Analyse les échanges et documents anonymisés ci-dessous et dresse :\n"
            "1) La chronologie précise des faits, alertes et décisions de l'employeur.\n"
            "2) Les éléments matériels caractérisant d'éventuels manquements (santé, sécurité, harcèlement, salaire).\n"
            "3) Les points à clarifier ou pièces complémentaires à réunir.\n"
            "4) En conclusion, la liste exacte des fichiers sources utiles (# SOURCE TRANSCRIPTION : ...).",
        ),
        (
            "3. Affaires familiales / Protection de l'enfance (JAF / juge des enfants)",
            "Tu es un assistant spécialisé en droit de la famille et protection de l'enfance.\n"
            "Synthétise objectivement les pièces anonymisées ci-dessous en mettant en avant :\n"
            "1) La chronologie des événements concernant l'enfant et l'organisation familiale.\n"
            "2) Les faits objectifs relatifs à l'intérêt supérieur de l'enfant, sa santé et sa scolarité.\n"
            "3) En conclusion, la liste exacte des fichiers sources utiles (# SOURCE TRANSCRIPTION : ...).",
        ),
        (
            "4. Contentieux civil / locatif / consommation (chronologie & preuves)",
            "Analyse de manière factuelle et neutre les documents anonymisés ci-dessous :\n"
            "1) Chronologie des engagements, incidents, relances et mises en demeure.\n"
            "2) Tableau des sommes, préjudices et justificatifs associés.\n"
            "3) En conclusion, la liste exacte des fichiers sources utiles (# SOURCE TRANSCRIPTION : ...).",
        ),
        (
            "5. Détection des contradictions et chronologie comparative",
            "Compare l'ensemble des déclarations, courriels, SMS et comptes rendus anonymisés ci-dessous.\n"
            "Relève uniquement les faits datés, les contradictions factuelles entre versions et les questions clés à poser.\n"
            "Termine par la liste exacte des fichiers sources pertinents (# SOURCE TRANSCRIPTION : ...).",
        ),
        (
            "6. Synthèse neutre et structurée (tous dossiers)",
            "Rédige une synthèse claire, neutre et structurée des documents anonymisés ci-dessous :\n"
            "1) Résumé exécutif en 10 lignes.\n"
            "2) Chronologie complète des événements datés.\n"
            "3) Liste exacte des fichiers sources les plus probants (# SOURCE TRANSCRIPTION : ...).",
        ),
    ]

    def __init__(self, root_dir: str) -> None:
        """Fonction __init__."""
        self.root_dir: str = os.path.abspath(root_dir)
        self.ws_manager: WorkspaceManager = WorkspaceManager(self.root_dir)
        self.workspaces_base_dir: str = self.ws_manager.workspaces_base_dir
        self.contacts_script: str = os.path.join(self.root_dir, "run_contacts.py")
        self.main_script: str = os.path.join(self.root_dir, "run_documents.py")

    def list_workspaces(self) -> List[Tuple[str, str]]:
        """Fonction list_workspaces."""
        return self.ws_manager.list_workspaces()

    def get_last_opened_workspace(self) -> str:
        """Fonction get_last_opened_workspace."""
        return self.ws_manager.get_last_opened_workspace()

    def save_last_opened_workspace(self, ini_path: str) -> None:
        """Fonction save_last_opened_workspace."""
        self.ws_manager.save_last_opened_workspace(ini_path)

    def create_workspace(self, workspace_name: str) -> str:
        """Fonction create_workspace."""
        return self.ws_manager.create_workspace(workspace_name)

    def resolve_workspace_paths(self, ini_path: str) -> Dict[str, str]:
        """Fonction resolve_workspace_paths."""
        return self.ws_manager.resolve_workspace_paths(ini_path)
    def reset_workspace_processing(self, ini_path: str) -> int:
        """Purge transcriptions, lots, exports et caches sans perdre les réglages."""
        paths = self.resolve_workspace_paths(ini_path)
        return WorkspaceResetService.reset_processing_outputs(paths)

    def _linked_manager(self, ini_path: str) -> LinkedSourcesManager:
        """Fonction _linked_manager."""
        return LinkedSourcesManager(self.resolve_workspace_paths(ini_path)["workspace_root"])

    def _contact_importer(self, ini_path: str) -> ContactCatalogImporter:
        """Fonction _contact_importer."""
        return ContactCatalogImporter(self.resolve_workspace_paths(ini_path), ini_path)

    def _sms_manager(self, ini_path: str) -> SmsFilterManager:
        """Fonction _sms_manager."""
        return SmsFilterManager(self.resolve_workspace_paths(ini_path), self._contact_importer(ini_path))

    def _chat_manager(self, ini_path: str) -> ChatFilterManager:
        """Fonction _chat_manager."""
        return ChatFilterManager(self.resolve_workspace_paths(ini_path), self._contact_importer(ini_path))

    def _duplicates_manager(self, ini_path: str) -> DuplicateFilesManager:
        """Fonction _duplicates_manager."""
        return DuplicateFilesManager(self.resolve_workspace_paths(ini_path))

    def load_duplicate_file_items(self, ini_path: str) -> List[Dict[str, Any]]:
        """Fonction load_duplicate_file_items."""
        return self._duplicates_manager(ini_path).find_duplicate_items()

    def save_duplicate_file_selection(self, ini_path: str, items: List[Dict[str, Any]]) -> Tuple[int, int]:
        """Fonction save_duplicate_file_selection."""
        return self._duplicates_manager(ini_path).save_selection(items)

    def list_linked_sources(self, ini_path: str) -> List[Dict[str, str]]:
        """Fonction list_linked_sources."""
        return self._linked_manager(ini_path).load_links()

    def inspect_storage_location(self, ini_path: str, target_path: str) -> Tuple[bool, str]:
        """Fonction inspect_storage_location."""
        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        return LinkedSourcesManager.classify_storage_location(target_path, ws_root)

    def register_or_copy_sources(self, ini_path: str, paths_list: List[str], copy_external: bool = False) -> Tuple[int, int]:
        """Fonction register_or_copy_sources."""
        paths = self.resolve_workspace_paths(ini_path)
        mgr = self._linked_manager(ini_path)
        added_links = copied_local = 0
        for p in paths_list:
            is_ext, lbl = LinkedSourcesManager.classify_storage_location(p, paths["workspace_root"])
            if is_ext and copy_external:
                copied_local += mgr.copy_paths_into_directory([p], paths["sources_dir"])
            else:
                added_links += mgr.add_links([p], storage_label=lbl)
        return added_links, copied_local
    def expand_linked_files(self, ini_path: str) -> Tuple[List[str], List[str]]:
        """Fonction expand_linked_files."""
        return self._linked_manager(ini_path).expand_linked_files(set())

    def remove_linked_source(self, ini_path: str, target_path: str) -> bool:
        """Retire une référence externe et purge les contacts issus uniquement de ce lien."""
        removed: bool = self._linked_manager(ini_path).remove_link(target_path)
        if removed:
            self._contact_importer(ini_path).sync_active_catalog_sources()
        return removed

    def import_contacts_csv(self, ini_path: str, source_file: str) -> str:
        """Fonction import_contacts_csv."""
        return self._contact_importer(ini_path).import_contact_file(source_file)

    def list_contact_csv_files(self, ini_path: str) -> List[str]:
        """Fonction list_contact_csv_files."""
        return self._contact_importer(ini_path).list_contact_files()

    def load_contact_filter_items(self, ini_path: str) -> List[Dict[str, Any]]:
        """Fonction load_contact_filter_items."""
        return self._contact_importer(ini_path).load_filter_items()

    def count_discovered_contacts(self, ini_path: str) -> int:
        """Retourne le nombre de contacts découverts (e-mails, chats, audit) du dossier."""
        return sum(1 for it in self.load_contact_filter_items(ini_path) if it.get("is_discovered"))

    def save_contact_filter_selection(self, ini_path: str, items: List[Dict[str, Any]]) -> int:
        """Fonction save_contact_filter_selection."""
        return self._contact_importer(ini_path).save_filter_selection(items)

    def rename_contact_item(self, ini_path: str, item: Dict[str, Any], new_name: str) -> str:
        """Renomme un contact et met à jour son alias dans les règles et décisions."""
        clean_new: str = new_name.strip()
        old_name: str = str(item.get("display_name") or "").strip()
        if not clean_new or clean_new == old_name:
            return old_name
        paths = self.resolve_workspace_paths(ini_path)
        c_dir: str = paths["contacts_dir"]
        new_alias: str = build_person_initial_alias("", "", fallback=clean_new)
        idents: List[str] = [str(x).strip() for x in item.get("identifiers", []) if str(x).strip()]
        rule_files: List[str] = [
            paths["contacts_file"],
            paths.get("discovered_contacts_file") or os.path.join(c_dir, "discovered_email_contacts.txt"),
            paths.get("discovered_chats_file") or os.path.join(c_dir, "discovered_chat_contacts.txt"),
            paths["manual_contacts_file"],
        ]
        for rpath in rule_files:
            if not rpath or not os.path.isfile(rpath):
                continue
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
                    elif lk in idents or rv == str(item.get("alias") or "").strip():
                        out_lines.append(f"{lk} = {new_alias}\n")
                        changed = True
                    else:
                        out_lines.append(raw_ln)
                if changed:
                    DocumentTextUtils.atomic_write_text(rpath, "".join(out_lines))
            except OSError:
                pass
        dec_path: str = os.path.join(c_dir, "contacts_decisions.json")
        if os.path.isfile(dec_path):
            try:
                with open(dec_path, "r", encoding="utf-8") as f_d:
                    decs = json.load(f_d)
                if isinstance(decs, dict) and old_name.lower() in decs:
                    decs[clean_new.lower()] = decs.pop(old_name.lower())
                    DocumentTextUtils.atomic_write_text(dec_path, json.dumps(decs, ensure_ascii=False, indent=2))
            except (OSError, json.JSONDecodeError):
                pass
        return clean_new

    def export_clean_contacts_roster(self, ini_path: str, items: List[Dict[str, Any]], output_path: str, format_label: str, scope: str = "both", source_filter: str = "all") -> int:
        """Exporte un carnet de contacts nettoyé selon statut, source et format."""
        from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter
        return CleanContactsRosterExporter.export_to_file(ini_path, items, output_path, format_label, scope=scope, source_filter=source_filter)
    def merge_contact_items(self, ini_path: str, selected_items: List[Dict[str, Any]], target_name: str, all_items: List[Dict[str, Any]]) -> str:
        """Fusionne plusieurs contacts sous une identité unifiée."""
        svc = ContactGroupingService(self.resolve_workspace_paths(ini_path))
        return svc.merge_contact_items(selected_items, target_name, all_items)

    def split_contact_item(self, ini_path: str, item: Dict[str, Any], all_items: List[Dict[str, Any]]) -> int:
        """Défusionne un contact multi-coordonnées en fiches distinctes."""
        svc = ContactGroupingService(self.resolve_workspace_paths(ini_path))
        return svc.split_contact_item(item, all_items)

    def assign_sms_phone_to_contact(self, ini_path: str, phone: str, target_contact: Dict[str, Any], all_items: List[Dict[str, Any]]) -> str:
        """Rattache un numéro SMS à un contact existant."""
        return SmsContactLinker(self.resolve_workspace_paths(ini_path)).assign_phone_to_existing_contact(phone, target_contact, all_items)

    def create_contact_for_sms_phone(self, ini_path: str, phone: str, new_name: str) -> str:
        """Crée un nouveau contact manuel pour un numéro SMS."""
        return SmsContactLinker(self.resolve_workspace_paths(ini_path)).create_contact_for_phone(phone, new_name)

    def list_sms_export_files(self, ini_path: str) -> List[str]:
        """Fonction list_sms_export_files."""
        return self._sms_manager(ini_path).list_export_files()

    def load_sms_number_filter_items(self, ini_path: str) -> List[Dict[str, Any]]:
        """Fonction load_sms_number_filter_items."""
        return self._sms_manager(ini_path).load_number_filter_items()

    def save_sms_number_filter_selection(self, ini_path: str, items: List[Dict[str, Any]]) -> int:
        """Fonction save_sms_number_filter_selection."""
        return self._sms_manager(ini_path).save_number_filter_selection(items)

    def list_chat_export_files(self, ini_path: str) -> List[str]:
        """Fonction list_chat_export_files."""
        return self._chat_manager(ini_path).list_export_files()

    def load_chat_conversation_filter_items(self, ini_path: str) -> List[Dict[str, Any]]:
        """Fonction load_chat_conversation_filter_items."""
        return self._chat_manager(ini_path).load_conversation_filter_items()

    def save_chat_conversation_filter_selection(self, ini_path: str, items: List[Dict[str, Any]]) -> int:
        """Fonction save_chat_conversation_filter_selection."""
        return self._chat_manager(ini_path).save_conversation_filter_selection(items)

    def list_archived_ai_files(self, ini_path: str) -> List[str]:
        """Fonction list_archived_ai_files."""
        archive_dir: str = os.path.join(self.resolve_workspace_paths(ini_path)["workspace_root"], "retour_ia_brut")
        if not os.path.isdir(archive_dir):
            return []
        return [os.path.abspath(os.path.join(archive_dir, fn)) for fn in sorted(os.listdir(archive_dir)) if not fn.startswith(".") and os.path.isfile(os.path.join(archive_dir, fn))]

    def archive_ai_input_files(self, ini_path: str, file_paths: List[str]) -> List[str]:
        """Fonction archive_ai_input_files."""
        archive_dir: str = os.path.join(self.resolve_workspace_paths(ini_path)["workspace_root"], "retour_ia_brut")
        return [DocumentDeanonymizer.archive_input_file(fp, archive_dir) for fp in file_paths if os.path.isfile(fp)]

    def analyze_ai_files_for_deanonymization(self, ini_path: str, file_paths: List[str]) -> Tuple[List[Dict[str, Any]], str, List[str]]:
        """Fonction analyze_ai_files_for_deanonymization."""
        deanonymizer = DocumentDeanonymizer(self.resolve_workspace_paths(ini_path))
        archived_files: List[str] = self.archive_ai_input_files(ini_path, file_paths)
        merged_text: str = "\n\n".join(DocumentDeanonymizer.read_document_text(fp) for fp in archived_files if os.path.isfile(fp))
        return deanonymizer.analyze_text(merged_text), merged_text, archived_files

    def export_deanonymized_ai_files(self, ini_path: str, file_paths: List[str], proposals: List[Dict[str, Any]]) -> Tuple[List[str], str]:
        """Fonction export_deanonymized_ai_files."""
        out_dir: str = os.path.join(self.resolve_workspace_paths(ini_path)["workspace_root"], "retour_ia_nominatif")
        exported: List[str] = [DocumentDeanonymizer.export_deanonymized_file(fp, out_dir, proposals) for fp in file_paths if os.path.isfile(fp)]
        return exported, out_dir

    def analyze_ai_report_for_dossier(self, ini_path: str, raw_ai_text: str) -> Tuple[str, List[Dict[str, Any]]]:
        """Désanonymise le compte-rendu IA et résout les pièces citées."""
        paths = self.resolve_workspace_paths(ini_path)
        deanon = DocumentDeanonymizer(paths)
        proposals = deanon.analyze_text(raw_ai_text)
        nominative_text: str = deanon.apply_replacements_to_text(raw_ai_text, proposals)
        cited_items = AuditReviewService.resolve_ai_cited_pieces_details(paths, raw_ai_text)
        return nominative_text, cited_items

    def build_complete_dossier_from_ai(self, ini_path: str, nominative_report_text: str, selected_extracted_files: Optional[Set[str]] = None, create_zip: bool = True, export_dir: Optional[str] = None) -> Tuple[int, str, str]:
        """Constitue le dossier complet nominatif + bordereau + pièces originales."""
        from doc_anonymizer.dossier_exporter import LawyerDossierExporter
        paths = self.resolve_workspace_paths(ini_path)
        cfg = PipelineConfig(ini_path)
        target_dir: str = export_dir or os.path.join(paths["workspace_root"], "dossier_complet_ia")
        exporter = LawyerDossierExporter(results_dir=paths["results_dir"], export_dir=target_dir, transcriptions_dir=paths["transcriptions_dir"], sources_dir=paths["sources_dir"], mapping_file=paths["mapping_file"], selected_extracted_files=selected_extracted_files, date_filter=cfg.date_filter, clean_metadata=cfg.clean_metadata_before_export)
        return exporter.export_ai_complete_dossier(nominative_report_text=nominative_report_text, create_zip=create_zip)

    def redact_workspace_pdfs(self, ini_path: str) -> Tuple[int, int, str]:
        """Caviarde visuellement tous les PDF du dossier actif."""
        cfg = PipelineConfig(ini_path)
        return PdfVisualRedactor(cfg).redact_all_pdfs()

    def detect_zip_files(self, ini_path: str) -> List[str]:
        """Fonction detect_zip_files."""
        return self.ws_manager.detect_zip_files(ini_path)

    def ensure_manual_contacts_file(self, ini_path: str) -> str:
        """Fonction ensure_manual_contacts_file."""
        from tools.sync_contacts import ContactsSynchronizer
        manual_path: str = self.resolve_workspace_paths(ini_path)["manual_contacts_file"]
        ContactsSynchronizer.ensure_manual_contacts_file(manual_path)
        return manual_path

    def build_cli_command(self, ini_path: str, mode: str) -> List[str]:
        """Fonction build_cli_command."""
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
        """Fonction auto_organize_dropped_files."""
        return self.ws_manager.auto_organize_dropped_files(ini_path)

    def load_dashboard_stats(self, ini_path: str) -> Dict[str, Any]:
        """Fonction load_dashboard_stats."""
        return AuditReviewService.load_dashboard_stats(self.resolve_workspace_paths(ini_path))

    def load_audit_candidates(self, ini_path: str) -> List[Tuple[str, str]]:
        """Fonction load_audit_candidates."""
        return AuditReviewService.load_audit_candidates(self.resolve_workspace_paths(ini_path))

    def load_audit_occurrences(self, ini_path: str, candidate: str) -> List[Dict[str, str]]:
        """Fonction load_audit_occurrences."""
        return AuditReviewService.load_audit_occurrences(self.resolve_workspace_paths(ini_path), candidate)

    def approve_audit_mask(self, ini_path: str, candidate: str, alias: str) -> None:
        """Fonction approve_audit_mask."""
        AuditReviewService.approve_audit_mask(self.resolve_workspace_paths(ini_path), candidate, alias)

    def exclude_audit_false_positive(self, ini_path: str, candidate: str) -> None:
        """Fonction exclude_audit_false_positive."""
        AuditReviewService.exclude_audit_false_positive(self.resolve_workspace_paths(ini_path), candidate)

    def resolve_ai_selected_extracted_files(self, ini_path: str, raw_ai_text: str) -> Set[str]:
        """Fonction resolve_ai_selected_extracted_files."""
        return AuditReviewService.resolve_ai_selected_extracted_files(self.resolve_workspace_paths(ini_path), raw_ai_text)
