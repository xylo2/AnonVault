# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Méthodes de désanonymisation, audit et dossier IA pour le contrôleur."""

import os
from typing import Any, Dict, List, Optional, Set, Tuple


class GuiControllerDeanonMixin:
    """Fournit les opérations d'audit, PDF, désanonymisation et dossier IA."""

    def resolve_workspace_paths(self, ini_path: str) -> Dict[str, str]:
        """Résout les chemins du dossier actif (implémenté par la sous-classe)."""
        raise NotImplementedError

    def list_archived_ai_files(self, ini_path: str) -> List[str]:
        """Liste les retours IA archivés dans retour_ia_brut/."""
        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        archive_dir: str = os.path.join(ws_root, "retour_ia_brut")
        if not os.path.isdir(archive_dir):
            return []
        return [
            os.path.abspath(os.path.join(archive_dir, fn))
            for fn in sorted(os.listdir(archive_dir))
            if not fn.startswith(".") and os.path.isfile(os.path.join(archive_dir, fn))
        ]

    def archive_ai_input_files(self, ini_path: str, file_paths: List[str]) -> List[str]:
        """Archive les fichiers IA dans retour_ia_brut."""
        from doc_anonymizer.deanonymizer import DocumentDeanonymizer

        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        archive_dir: str = os.path.join(ws_root, "retour_ia_brut")
        return [
            DocumentDeanonymizer.archive_input_file(fp, archive_dir)
            for fp in file_paths
            if os.path.isfile(fp)
        ]

    def analyze_ai_files_for_deanonymization(
        self, ini_path: str, file_paths: List[str]
    ) -> Tuple[List[Dict[str, Any]], str, List[str]]:
        """Analyse les fichiers IA pour désanonymisation."""
        from doc_anonymizer.deanonymizer import DocumentDeanonymizer

        paths = self.resolve_workspace_paths(ini_path)
        deanonymizer = DocumentDeanonymizer(paths)
        archived: List[str] = self.archive_ai_input_files(ini_path, file_paths)
        merged: str = "\n\n".join(
            DocumentDeanonymizer.read_document_text(fp)
            for fp in archived
            if os.path.isfile(fp)
        )
        return deanonymizer.analyze_text(merged), merged, archived

    def export_deanonymized_ai_files(
        self,
        ini_path: str,
        file_paths: List[str],
        proposals: List[Dict[str, Any]],
    ) -> Tuple[List[str], str]:
        """Exporte les fichiers désanonymisés."""
        from doc_anonymizer.deanonymizer import DocumentDeanonymizer

        ws_root: str = self.resolve_workspace_paths(ini_path)["workspace_root"]
        out_dir: str = os.path.join(ws_root, "retour_ia_nominatif")
        exported: List[str] = [
            DocumentDeanonymizer.export_deanonymized_file(fp, out_dir, proposals)
            for fp in file_paths
            if os.path.isfile(fp)
        ]
        return exported, out_dir

    def analyze_ai_report_for_dossier(
        self, ini_path: str, raw_ai_text: str
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """Désanonymise le compte-rendu IA et résout les pièces citées."""
        from doc_anonymizer.audit_review_service import AuditReviewService
        from doc_anonymizer.deanonymizer import DocumentDeanonymizer

        paths = self.resolve_workspace_paths(ini_path)
        deanon = DocumentDeanonymizer(paths)
        proposals = deanon.analyze_text(raw_ai_text)
        nom_txt: str = deanon.apply_replacements_to_text(raw_ai_text, proposals)
        cited = AuditReviewService.resolve_ai_cited_pieces_details(paths, raw_ai_text)
        return nom_txt, cited

    def build_complete_dossier_from_ai(
        self,
        ini_path: str,
        nominative_report_text: str,
        selected_extracted_files: Optional[Set[str]] = None,
        create_zip: bool = True,
        export_dir: Optional[str] = None,
        deduplicate_email_history: bool = True,
    ) -> Tuple[int, str, str]:
        """Constitue le dossier complet nominatif + bordereau + pièces."""
        from doc_anonymizer.config_manager import PipelineConfig
        from doc_anonymizer.dossier_exporter import LawyerDossierExporter

        paths = self.resolve_workspace_paths(ini_path)
        cfg = PipelineConfig(ini_path)
        target_dir: str = export_dir or os.path.join(
            paths["workspace_root"], "dossier_complet_ia"
        )
        exporter = LawyerDossierExporter(
            results_dir=paths["results_dir"],
            export_dir=target_dir,
            transcriptions_dir=paths["transcriptions_dir"],
            sources_dir=paths["sources_dir"],
            mapping_file=paths["mapping_file"],
            selected_extracted_files=selected_extracted_files,
            date_filter=cfg.date_filter,
            clean_metadata=cfg.clean_metadata_before_export,
            deduplicate_email_history=deduplicate_email_history,
        )
        return exporter.export_ai_complete_dossier(
            nominative_report_text=nominative_report_text, create_zip=create_zip
        )

    def redact_workspace_pdfs(self, ini_path: str) -> Tuple[int, int, str]:
        """Caviarde visuellement tous les PDF du dossier actif."""
        from doc_anonymizer.config_manager import PipelineConfig
        from doc_anonymizer.pdf_visual_redactor import PdfVisualRedactor

        cfg = PipelineConfig(ini_path)
        return PdfVisualRedactor(cfg).redact_all_pdfs()

    def load_dashboard_stats(self, ini_path: str) -> Dict[str, Any]:
        """Charge les statistiques du tableau de bord."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        return AuditReviewService.load_dashboard_stats(paths)

    def load_audit_candidates(self, ini_path: str) -> List[Tuple[str, str]]:
        """Charge les noms résiduels à vérifier."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        return AuditReviewService.load_audit_candidates(paths)

    def load_audit_occurrences(
        self, ini_path: str, candidate: str
    ) -> List[Dict[str, str]]:
        """Recherche les occurrences d'un candidat d'audit."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        return AuditReviewService.load_audit_occurrences(paths, candidate)

    def approve_audit_mask(self, ini_path: str, candidate: str, alias: str) -> None:
        """Valide le masquage d'un candidat d'audit."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        AuditReviewService.approve_audit_mask(paths, candidate, alias)

    def exclude_audit_false_positive(self, ini_path: str, candidate: str) -> None:
        """Ignore un faux positif d'audit."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        AuditReviewService.exclude_audit_false_positive(paths, candidate)

    def reset_audit_decision(self, ini_path: str, candidate: str) -> None:
        """Remet un candidat d'audit en statut 'À vérifier'."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        AuditReviewService.reset_audit_decision(paths, candidate)

    def resolve_ai_selected_extracted_files(
        self, ini_path: str, raw_ai_text: str
    ) -> Set[str]:
        """Résout les fichiers extraits cités dans un retour IA."""
        from doc_anonymizer.audit_review_service import AuditReviewService

        paths = self.resolve_workspace_paths(ini_path)
        return AuditReviewService.resolve_ai_selected_extracted_files(
            paths, raw_ai_text
        )
