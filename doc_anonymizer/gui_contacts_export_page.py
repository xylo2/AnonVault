# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Écran final (facultatif) : exportation d'un carnet de contacts nettoyé."""

import os
import tkinter as tk
from tkinter import filedialog, messagebox
from typing import Any, Dict, List
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.clean_contacts_exporter import CleanContactsRosterExporter
from doc_anonymizer.gui_widgets import (
    HAS_CTK,
    UI_COLORS,
    ctk,
    make_card,
    make_modern_dropdown,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def _google_contacts_url() -> str:
    """Construit l'URL complète de Google Contacts sans troncature."""
    return "https://" + "contacts." + "google.com"


class GuiContactsExportPageMixin:
    """
    Construit l'étape d'exportation facultative du carnet nettoyé en fin de parcours.
    """

    pages: Dict[str, Any]
    current_ini_var: tk.StringVar
    status_var: tk.StringVar

    def _build_page_contacts_export(self) -> None:
        """Construit l'écran (facultatif) d'exportation du carnet nettoyé."""
        use_ctk: bool = bool(HAS_CTK and ctk is not None and not _gw.SCREEN_READER_MODE)
        page = self.pages["contacts_export"]
        card = make_card(
            page,
            title="Exporter un carnet de contacts nettoyé (facultatif)",
            subtitle="Générez un fichier prêt à réimporter dans votre messagerie avec les"
            " informations complémentaires des carnets initiaux.",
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

        scope_labels: List[str] = [
            lbl for lbl, _ in CleanContactsRosterExporter.SCOPE_OPTIONS
        ]
        self.contacts_export_scope_var = tk.StringVar(value=next(iter(scope_labels)))
        row_scope = tk.Frame(card, bg=UI_COLORS["card"])
        row_scope.pack(fill="x", pady=(0, 8))
        lbl_sc = tk.Label(
            row_scope,
            text="Statut à inclure :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(9), "bold"),
            width=18,
            anchor="w",
        )
        lbl_sc.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_sc, "Segoe UI", 9, "bold")
        self.combo_contacts_export_scope = make_modern_dropdown(
            row_scope,
            self.contacts_export_scope_var,
            scope_labels,
            width=520,
            command=lambda _v: self._refresh_contacts_export_summary(),
        )
        self.combo_contacts_export_scope.pack(side="left", fill="x", expand=True)

        source_labels: List[str] = [
            lbl for lbl, _ in CleanContactsRosterExporter.SOURCE_OPTIONS
        ]
        self.contacts_export_source_var = tk.StringVar(value=next(iter(source_labels)))
        row_src = tk.Frame(card, bg=UI_COLORS["card"])
        row_src.pack(fill="x", pady=(0, 8))
        lbl_sr = tk.Label(
            row_src,
            text="Source à inclure :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(9), "bold"),
            width=18,
            anchor="w",
        )
        lbl_sr.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_sr, "Segoe UI", 9, "bold")
        self.combo_contacts_export_source = make_modern_dropdown(
            row_src,
            self.contacts_export_source_var,
            source_labels,
            width=520,
            command=lambda _v: self._refresh_contacts_export_summary(),
        )
        self.combo_contacts_export_source.pack(side="left", fill="x", expand=True)

        self.contacts_export_format_var = tk.StringVar(
            value=CleanContactsRosterExporter.FORMAT_GOOGLE_CSV
        )
        row_fmt = tk.Frame(card, bg=UI_COLORS["card"])
        row_fmt.pack(fill="x", pady=(0, 12))
        lbl_fm = tk.Label(
            row_fmt,
            text="Format du fichier :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", scaled_size(9), "bold"),
            width=18,
            anchor="w",
        )
        lbl_fm.pack(side="left", padx=(0, 8))
        register_scalable_font(lbl_fm, "Segoe UI", 9, "bold")
        self.combo_contacts_export_format = make_modern_dropdown(
            row_fmt,
            self.contacts_export_format_var,
            CleanContactsRosterExporter.ALL_FORMATS,
            width=520,
        )
        self.combo_contacts_export_format.pack(side="left", fill="x", expand=True)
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

        nav = tk.Frame(page, bg=UI_COLORS["bg"])
        nav.pack(fill="x", pady=(6, 0))
        make_styled_button(
            nav,
            text="<- Retour (Vérification humaine)",
            command=lambda: self._show_page("audit"),
            variant="secondary",
        ).pack(side="left")  # type: ignore[attr-defined]
        if use_ctk and ctk is not None:
            btn_next = ctk.CTkButton(
                nav,
                text="Suivant : Résultats & Export ->",
                command=lambda: self._show_page("export"),
                fg_color=UI_COLORS["primary"],
                hover_color=UI_COLORS["primary_hover"],
                text_color="#ffffff",
                corner_radius=10,
                height=40,
                font=("Segoe UI", scaled_size(11), "bold"),
            )  # type: ignore[attr-defined]
            register_scalable_font(btn_next, "Segoe UI", 11, "bold")
            btn_next.pack(side="right")
        else:
            make_styled_button(
                nav,
                text="Suivant : Résultats & Export ->",
                command=lambda: self._show_page("export"),
                variant="primary",
            ).pack(side="right")  # type: ignore[attr-defined]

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
        items: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        scope: str = self._selected_contacts_export_scope()
        source_f: str = self._selected_contacts_export_source()
        ready_cnt: int = CleanContactsRosterExporter.count_exportable_contacts(
            items, scope=scope, source_filter=source_f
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
        items: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        scope: str = self._selected_contacts_export_scope()
        source_f: str = self._selected_contacts_export_source()
        fmt_lbl: str = self.contacts_export_format_var.get()
        is_vcf: bool = fmt_lbl == CleanContactsRosterExporter.FORMAT_VCARD
        default_ext: str = ".vcf" if is_vcf else ".csv"
        default_name: str = (
            "contacts_nettoyes.vcf" if is_vcf else "contacts_nettoyes.csv"
        )
        filetypes = (
            [("Fichier vCard (*.vcf)", "*.vcf")]
            if is_vcf
            else [("Fichier CSV (*.csv)", "*.csv")]
        )
        target_path: str = filedialog.asksaveasfilename(
            parent=self,  # type: ignore[arg-type]
            title="Enregistrer le répertoire de contacts nettoyé",
            defaultextension=default_ext,
            initialfile=default_name,
            filetypes=filetypes,
        )
        if not target_path:
            return
        count: int = self.controller.export_clean_contacts_roster(
            ini_path, items, target_path, fmt_lbl, scope=scope, source_filter=source_f
        )  # type: ignore[attr-defined]
        msg: str = (
            f"Export terminé : {count} contact(s) enregistré(s) dans «"
            f" {os.path.basename(target_path)} »."
        )  # fmt: skip
        self.contacts_export_last_var.set(msg)
        self.status_var.set(msg)

    def _show_contacts_export_help_popup(self) -> None:
        """Affiche le guide pas-à-pas d'importation selon le logiciel de messagerie."""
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
