# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Fenêtre modale de configuration d'un dossier de travail."""

import os
import tkinter as tk
from typing import Any, Callable, Dict, Optional, Tuple
from desktop_app_kit import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
    theme as _dak_theme,
)
from doc_anonymizer.app_activity_logger import AppActivityLogger
from doc_anonymizer.workspace_settings_store import WorkspaceSettingsManager


class WorkspaceSettingsDialog(tk.Toplevel):
    """Fenêtre modale permettant de configurer les paramètres du dossier."""

    def __init__(
        self,
        parent: tk.Misc,
        ini_path: str,
        on_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initialise la fenêtre modale avec dimensions adaptées au zoom."""
        super().__init__(parent)
        self.ini_path: str = ini_path
        self.on_saved = on_saved
        self.title("Paramètres du dossier actif")
        scale: float = max(1.0, float(getattr(_dak_theme, "UI_FONT_SCALE", 1.0)))
        win_w: int = min(
            int(round(760 * scale)), max(640, self.winfo_screenwidth() - 60)
        )
        win_h: int = min(
            int(round(730 * scale)), max(540, self.winfo_screenheight() - 80)
        )
        self.initial_size: Tuple[int, int] = (win_w, win_h)
        self.geometry(f"{win_w}x{win_h}")
        self.minsize(640, 540)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        data = WorkspaceSettingsManager.load_settings(ini_path)
        self._build_ui(data)

    def _open_activity_log(self) -> None:
        """Ouvre le fichier journal anonymisé du dossier actif."""
        ws_root: str = os.path.dirname(os.path.abspath(self.ini_path))
        AppActivityLogger.open_log_file(ws_root, ini_path=self.ini_path)

    def _build_ui(self, data: Dict[str, Any]) -> None:
        """Construit les en-têtes, cartes d'options et boutons de la modale."""
        hdr = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=18, pady=12)
        hdr.pack(fill="x")
        lbl_h = tk.Label(
            hdr,
            text="Paramètres d'anonymisation et d'extraction du dossier",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        lbl_h.pack(anchor="w")
        register_scalable_font(lbl_h, "Segoe UI", 11, "bold")
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=16, pady=12)
        body.pack(fill="both", expand=True)
        self._build_anon_card(body, data)
        self._build_extraction_card(body, data)
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=16, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer,
            text="Ouvrir le journal",
            command=self._open_activity_log,
            variant="secondary",
            tooltip="Ouvrir le journal d'activité anonymisé du dossier",
        ).pack(side="left")
        make_styled_button(
            footer, text="Annuler", command=self.destroy, variant="secondary"
        ).pack(side="right")
        make_styled_button(
            footer,
            text="Enregistrer les paramètres",
            command=self._save,
            variant="primary",
        ).pack(side="right", padx=(0, 8))

    def _build_anon_checkboxes(self, card_anon: tk.Frame, data: Dict[str, Any]) -> None:
        """Ajoute les cases à cocher de protection et de réversibilité."""
        self.numbered_var = tk.BooleanVar(value=bool(data["numbered_placeholders"]))
        self.ssn_var = tk.BooleanVar(value=bool(data["mask_ssn"]))
        self.addr_var = tk.BooleanVar(value=bool(data["mask_addresses"]))
        self.fin_var = tk.BooleanVar(value=bool(data["mask_financial_and_admin_ids"]))
        self.url_var = tk.BooleanVar(value=bool(data["mask_urls"]))
        self.visual_pdf_var = tk.BooleanVar(value=bool(data["visual_pdf_redaction"]))
        self.clean_meta_var = tk.BooleanVar(
            value=bool(data.get("clean_metadata_before_export", True))
        )
        items = (
            (
                self.numbered_var,
                "Balises numérotées ([LIEU_01], [DATE_01]) pour désanonymisation",
            ),
            (self.ssn_var, "Masquer les numéros de Sécurité sociale (NIR)"),
            (self.addr_var, "Masquer les adresses postales et établissements"),
            (self.fin_var, "Masquer IBAN, références bancaires, CNI et plaques"),
            (self.url_var, "Masquer les liens web (URLs)"),
            (self.visual_pdf_var, "Caviardage PDF visuel irréversible"),
            (self.clean_meta_var, "Nettoyer les métadonnées cachées avant export"),
        )
        for var, txt in items:
            tk.Checkbutton(
                card_anon,
                text=txt,
                variable=var,
                bg=UI_COLORS["card"],
                fg=UI_COLORS["text"],
                font=("Segoe UI", 9),
            ).pack(anchor="w")

    def _build_anon_card(self, body: tk.Frame, data: Dict[str, Any]) -> None:
        """Construit la carte des options d'anonymisation et de réversibilité."""
        card_anon = make_card(
            body, title="Protection & Réversibilité", accent_color="#2563eb"
        )
        tk.Label(
            card_anon,
            text="Dates de naissance exactes à masquer (séparées par des virgules) :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        self.birth_dates_var = tk.StringVar(value=str(data["masked_birth_dates"]))
        make_modern_entry(
            card_anon,
            self.birth_dates_var,
            width=460,
            placeholder="Ex. 14/07/1985, 02/05/2013",
        ).pack(anchor="w", pady=(3, 8))
        tk.Label(
            card_anon,
            text="Communes ou lieux supplémentaires à masquer :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        self.extra_locs_var = tk.StringVar(value=str(data["extra_locations"]))
        make_modern_entry(
            card_anon,
            self.extra_locs_var,
            width=460,
            placeholder="Ex. Ville-Alpha, Bourg-Beta",
        ).pack(anchor="w", pady=(3, 8))
        row_tok = tk.Frame(card_anon, bg=UI_COLORS["card"])
        row_tok.pack(fill="x", pady=(0, 6))
        tk.Label(
            row_tok,
            text="Volume maximal par dossier batch IA (en tokens) :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self.max_tokens_var = tk.StringVar(
            value=str(data.get("max_batch_tokens", 60000))
        )
        make_modern_entry(
            row_tok, self.max_tokens_var, width=110, placeholder="60000"
        ).pack(side="left", padx=(8, 0))
        self._build_anon_checkboxes(card_anon, data)

    def _build_date_range_row(self, card_ext: tk.Frame, data: Dict[str, Any]) -> None:
        """Construit la ligne de sélection de période chronologique."""
        row_dates = tk.Frame(card_ext, bg=UI_COLORS["card"])
        row_dates.pack(fill="x", pady=(0, 6))
        tk.Label(
            row_dates,
            text="Filtre chronologique — Du :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self.date_from_var = tk.StringVar(value=str(data["date_from"]))
        make_modern_entry(
            row_dates, self.date_from_var, width=130, placeholder="JJ/MM/AAAA"
        ).pack(side="left", padx=(6, 10))
        tk.Label(
            row_dates,
            text="au :",
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        self.date_to_var = tk.StringVar(value=str(data["date_to"]))
        make_modern_entry(
            row_dates, self.date_to_var, width=130, placeholder="JJ/MM/AAAA"
        ).pack(side="left", padx=(6, 0))

    def _build_extraction_card(self, body: tk.Frame, data: Dict[str, Any]) -> None:
        """Construit la carte des options OCR, transcription vocale et période."""
        card_ext = make_card(
            body,
            title="Extraction OCR, Audio & Période chronologique",
            accent_color="#059669",
        )
        self._build_date_range_row(card_ext, data)
        self.ocr_var = tk.BooleanVar(value=bool(data["enable_ocr"]))
        self.audio_var = tk.BooleanVar(value=bool(data["enable_audio"]))
        self.diarization_var = tk.BooleanVar(value=bool(data["enable_diarization"]))
        tk.Checkbutton(
            card_ext,
            text="Activer la reconnaissance de texte sur images et PDF scannés (OCR)",
            variable=self.ocr_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9),
        ).pack(anchor="w")
        row_w = tk.Frame(card_ext, bg=UI_COLORS["card"])
        row_w.pack(fill="x", pady=(4, 0))
        tk.Checkbutton(
            row_w,
            text="Activer la transcription audio/vidéo — Modèle Whisper :",
            variable=self.audio_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9),
        ).pack(side="left")
        self.whisper_var = tk.StringVar(value=str(data["whisper_model"]))
        make_modern_dropdown(
            row_w, self.whisper_var, WorkspaceSettingsManager.WHISPER_MODELS, width=120
        ).pack(side="left", padx=(8, 0))
        tk.Checkbutton(
            card_ext,
            text="Distinguer automatiquement les interlocuteurs (Interlocuteur_1...)",
            variable=self.diarization_var,
            bg=UI_COLORS["card"],
            fg=UI_COLORS["text"],
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

    def _save(self) -> None:
        """Enregistre les valeurs saisies et ferme la modale."""
        WorkspaceSettingsManager.save_settings(
            self.ini_path,
            {
                "masked_birth_dates": self.birth_dates_var.get(),
                "extra_locations": self.extra_locs_var.get(),
                "max_batch_tokens": self.max_tokens_var.get(),
                "numbered_placeholders": self.numbered_var.get(),
                "mask_ssn": self.ssn_var.get(),
                "mask_addresses": self.addr_var.get(),
                "mask_financial_and_admin_ids": self.fin_var.get(),
                "mask_urls": self.url_var.get(),
                "visual_pdf_redaction": self.visual_pdf_var.get(),
                "clean_metadata_before_export": self.clean_meta_var.get(),
                "enable_ocr": self.ocr_var.get(),
                "enable_audio": self.audio_var.get(),
                "enable_diarization": self.diarization_var.get(),
                "date_from": self.date_from_var.get(),
                "date_to": self.date_to_var.get(),
                "whisper_model": self.whisper_var.get(),
            },
        )
        AppActivityLogger.invalidate_sanitizer(self.ini_path)
        if self.on_saved is not None:
            self.on_saved()
        self.destroy()
