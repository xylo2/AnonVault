# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran final (facultatif) : exportation d'un carnet de contacts nettoyé."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)
from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter
from doc_anonymizer.gui_paginated_page_helper import build_step_footer_nav


def _google_contacts_url() -> str:
    """Construit l'URL complète de Google Contacts sans troncature."""
    return "https://" + "contacts." + "google.com"


def _add_labeled_dropdown_row(
    parent: tk.Frame,
    label_text: str,
    var: tk.StringVar,
    options: List[str],
    pad_bottom: int = 8,
    command: Any = None,
) -> Any:
    """Construit une ligne libellé + menu déroulant moderne alignée."""
    row = tk.Frame(parent, bg=UI_COLORS["card"])
    row.pack(fill="x", pady=(0, pad_bottom))
    lbl = tk.Label(
        row,
        text=label_text,
        bg=UI_COLORS["card"],
        fg=UI_COLORS["text"],
        font=("Segoe UI", scaled_size(9), "bold"),
        width=18,
        anchor="w",
    )
    lbl.pack(side="left", padx=(0, 8))
    register_scalable_font(lbl, "Segoe UI", 9, "bold")
    combo = make_modern_dropdown(row, var, options, width=520, command=command)
    combo.pack(side="left", fill="x", expand=True)
    return combo


class GuiContactsExportPageMixin:
    """Construit l'étape d'exportation facultative du carnet nettoyé."""

    pages: Dict[str, Any]
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _build_contacts_export_controls(self, card: tk.Frame) -> None:
        """Construit les menus déroulants et boutons d'action d'export."""
        scope_labels = [lbl for lbl, _ in CleanContactsRosterExporter.SCOPE_OPTIONS]
        self.contacts_export_scope_var = tk.StringVar(value=next(iter(scope_labels)))
        self.combo_contacts_export_scope = _add_labeled_dropdown_row(
            card,
            "Statut à inclure :",
            self.contacts_export_scope_var,
            scope_labels,
            command=lambda _v: self._refresh_contacts_export_summary(),
        )
        source_labels = [lbl for lbl, _ in CleanContactsRosterExporter.SOURCE_OPTIONS]
        self.contacts_export_source_var = tk.StringVar(value=next(iter(source_labels)))
        self.combo_contacts_export_source = _add_labeled_dropdown_row(
            card,
            "Source à inclure :",
            self.contacts_export_source_var,
            source_labels,
            command=lambda _v: self._refresh_contacts_export_summary(),
        )
        self.contacts_export_format_var = tk.StringVar(
            value=CleanContactsRosterExporter.FORMAT_GOOGLE_CSV
        )
        self.combo_contacts_export_format = _add_labeled_dropdown_row(
            card,
            "Format du fichier :",
            self.contacts_export_format_var,
            CleanContactsRosterExporter.ALL_FORMATS,
            pad_bottom=12,
        )
        btn_row = tk.Frame(card, bg=UI_COLORS["card"])
        btn_row.pack(fill="x", pady=(0, 8))
        make_styled_button(
            btn_row,
            text="Exporter mon carnet de contacts...",
            command=self._export_clean_contacts_roster_ui,
            variant="primary",
        ).pack(side="left", padx=(0, 8))
        make_styled_button(
            btn_row,
            text="Comment importer ce fichier ?",
            command=self._show_contacts_export_help_popup,
            variant="secondary",
        ).pack(side="left")

    def _build_page_contacts_export(self) -> None:
        """Construit l'écran (facultatif) d'exportation du carnet nettoyé."""
        page = self.pages["contacts_export"]
        card = make_card(
            page,
            title="Exporter un carnet de contacts nettoyé (facultatif)",
            subtitle=(
                "Générez un fichier prêt à réimporter dans votre messagerie avec les"
                " informations complémentaires des carnets initiaux."
            ),
            accent_color="#059669",
        )
        self.contacts_export_summary_var = tk.StringVar(
            value="0 contact(s) prêt(s) pour l'export."
        )
        lbl_sum = tk.Label(
            card,
            textvariable=self.contacts_export_summary_var,
            bg=UI_COLORS["card"],
            fg="#047857",
            font=("Segoe UI", scaled_size(10), "bold"),
        )
        lbl_sum.pack(anchor="w", pady=(0, 10))
        register_scalable_font(lbl_sum, "Segoe UI", 10, "bold")
        self._build_contacts_export_controls(card)
        self.contacts_export_last_var = tk.StringVar(
            value="Aucun fichier exporté pour le moment (cette étape est facultative)."
        )
        lbl_last = tk.Label(
            card,
            textvariable=self.contacts_export_last_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["muted"],
            font=("Segoe UI", scaled_size(8)),
        )
        lbl_last.pack(anchor="w")
        register_scalable_font(lbl_last, "Segoe UI", 8, "normal")
        build_step_footer_nav(
            page,
            "<- Retour (Vérification humaine)",
            lambda: self._show_page("audit"),  # type: ignore[attr-defined]
            "Suivant : Résultats & Export ->",
            lambda: self._show_page("export"),  # type: ignore[attr-defined]
        )

    def _selected_contacts_export_scope(self) -> str:
        """Retourne le code périmètre ('both', 'keep', 'undecided') sélectionné."""
        raw_lbl: str = (
            self.contacts_export_scope_var.get()
            if hasattr(self, "contacts_export_scope_var")
            else ""
        )
        for lbl, code in CleanContactsRosterExporter.SCOPE_OPTIONS:
            if lbl == raw_lbl:
                return code
        return CleanContactsRosterExporter.SCOPE_BOTH

    def _selected_contacts_export_source(self) -> str:
        """Retourne le code source ('all', 'catalog', 'discovered') sélectionné."""
        raw_lbl: str = (
            self.contacts_export_source_var.get()
            if hasattr(self, "contacts_export_source_var")
            else ""
        )
        for lbl, code in CleanContactsRosterExporter.SOURCE_OPTIONS:
            if lbl == raw_lbl:
                return code
        return CleanContactsRosterExporter.SOURCE_ALL

    def _refresh_contacts_export_summary(self) -> None:
        """Met à jour le résumé des contacts inclus et exclus avant export."""
        if not hasattr(self, "contacts_export_summary_var"):
            return
        items: List[Dict[str, Any]] = getattr(self, "contact_filter_items", list())
        ready_cnt: int = CleanContactsRosterExporter.count_exportable_contacts(
            items,
            scope=self._selected_contacts_export_scope(),
            source_filter=self._selected_contacts_export_source(),
        )
        ignored_cnt: int = sum(
            1
            for it in items
            if str(
                it.get("decision") or ("keep" if it.get("selected", True) else "ignore")
            )
            == "ignore"
        )
        self.contacts_export_summary_var.set(
            f"{ready_cnt} contact(s) sélectionné(s) pour l'export • {ignored_cnt}"
            " contact(s) mis de côté exclu(s)."
        )

    def _export_clean_contacts_roster_ui(self) -> None:
        """Ouvre le sélecteur de destination et génère le carnet nettoyé."""
        ini_path: str = self.current_ini_var.get()
        items: List[Dict[str, Any]] = getattr(self, "contact_filter_items", list())
        fmt_lbl: str = self.contacts_export_format_var.get()
        is_vcf: bool = fmt_lbl == CleanContactsRosterExporter.FORMAT_VCARD
        target_path: str = filedialog.asksaveasfilename(
            parent=self,  # type: ignore[arg-type]
            title="Enregistrer le répertoire de contacts nettoyé",
            defaultextension=".vcf" if is_vcf else ".csv",
            initialfile="contacts_nettoyes.vcf" if is_vcf else "contacts_nettoyes.csv",
            filetypes=(
                [("Fichier vCard (*.vcf)", "*.vcf")]
                if is_vcf
                else [("Fichier CSV (*.csv)", "*.csv")]
            ),
        )
        if not target_path:
            return
        count: int = self.controller.export_clean_contacts_roster(
            ini_path,
            items,
            target_path,
            fmt_lbl,
            scope=self._selected_contacts_export_scope(),
            source_filter=self._selected_contacts_export_source(),
        )
        msg: str = (
            f"Export terminé : {count} contact(s) enregistré(s) dans «"
            f" {os.path.basename(target_path)} »."
        )
        self.contacts_export_last_var.set(msg)
        self.status_var.set(msg)

    def _show_contacts_export_help_popup(self) -> None:
        """Affiche le guide pas-à-pas d'importation selon le logiciel."""
        help_text: str = (
            "1. Gmail / Google Contacts (Android & Web) :\n"
            "   • Choisissez « CSV Google Contacts (.csv) ».\n"
            f"   • Ouvrez {_google_contacts_url()} -> Importer -> Sélectionnez le"
            " fichier.\n"
            "   • Conseil : importez sous un libellé temporaire pour vérifier avant"
            " fusion.\n\n"
            "2. Apple iPhone / Mac / iCloud & Thunderbird :\n"
            "   • Choisissez « vCard 3.0 (.vcf) ».\n"
            "   • Sur iCloud.com -> Contacts -> roue dentée -> Importer vCard.\n"
            "   • Sur Thunderbird -> Carnet d'adresses -> Importer -> Fichier"
            " vCard.\n\n"
            "3. Microsoft Outlook / Excel :\n"
            "   • Choisissez « CSV Outlook / Excel (.csv) ».\n"
            "   • Dans Outlook -> Fichier -> Ouvrir et exporter -> Importer/Exporter."
        )
        messagebox.showinfo(
            "Comment utiliser le répertoire exporté ?", help_text, parent=self
        )  # type: ignore[arg-type]
