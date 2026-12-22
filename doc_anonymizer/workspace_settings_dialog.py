# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestion et dialogue de configuration d'un dossier de travail."""

import configparser
import os
import tkinter as tk
from typing import Any, Callable, Dict, Optional, Tuple
from doc_anonymizer import gui_widgets as _gw
from doc_anonymizer.gui_widgets import (
    UI_COLORS,
    make_card,
    make_modern_dropdown,
    make_modern_entry,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


class WorkspaceSettingsManager:
    """Lit et sauvegarde les paramètres d'extraction et d'anonymisation."""

    WHISPER_MODELS = ["tiny", "base", "small", "medium"]

    @staticmethod
    def load_settings(ini_path: str) -> Dict[str, Any]:
        """Charge les paramètres d'anonymisation et d'extraction depuis config.ini."""
        cfg = configparser.ConfigParser()
        if ini_path and os.path.isfile(ini_path):
            cfg.read(ini_path, encoding="utf-8")
        return {
            "masked_birth_dates": cfg.get(
                "anonymization", "masked_birth_dates", fallback=""
            ).strip(),
            "numbered_placeholders": cfg.getboolean(
                "anonymization", "numbered_placeholders", fallback=False
            ),
            "mask_ssn": cfg.getboolean("anonymization", "mask_ssn", fallback=True),
            "mask_addresses": cfg.getboolean(
                "anonymization", "mask_addresses", fallback=True
            ),
            "mask_financial_and_admin_ids": cfg.getboolean(
                "anonymization", "mask_financial_and_admin_ids", fallback=True
            ),
            "mask_urls": cfg.getboolean("anonymization", "mask_urls", fallback=True),
            "visual_pdf_redaction": cfg.getboolean(
                "anonymization", "visual_pdf_redaction", fallback=False
            ),
            "clean_metadata_before_export": cfg.getboolean(
                "anonymization", "clean_metadata_before_export", fallback=True
            ),
            "extra_locations": cfg.get(
                "anonymizer", "extra_locations", fallback=""
            ).strip(),
            "enable_ocr": cfg.getboolean("extraction", "enable_ocr", fallback=True),
            "enable_audio": cfg.getboolean("extraction", "enable_audio", fallback=True),
            "enable_diarization": cfg.getboolean(
                "extraction", "enable_diarization", fallback=True
            ),
            "whisper_model": cfg.get(
                "extraction", "whisper_model", fallback="base"
            ).strip()
            or "base",
            "date_from": cfg.get("extraction", "date_from", fallback="").strip(),
            "date_to": cfg.get("extraction", "date_to", fallback="").strip(),
        }

    @staticmethod
    def save_settings(ini_path: str, values: Dict[str, Any]) -> None:
        """Sauvegarde les paramètres d'anonymisation et d'extraction dans config.ini."""
        cfg = configparser.ConfigParser()
        if ini_path and os.path.isfile(ini_path):
            cfg.read(ini_path, encoding="utf-8")
        for sec in ("anonymization", "anonymizer", "extraction"):
            if not cfg.has_section(sec):
                cfg.add_section(sec)
        cfg.set(
            "anonymization",
            "masked_birth_dates",
            str(values.get("masked_birth_dates") or "").strip(),
        )
        cfg.set(
            "anonymization",
            "numbered_placeholders",
            "true" if values.get("numbered_placeholders") else "false",
        )
        cfg.set(
            "anonymization", "mask_ssn", "true" if values.get("mask_ssn") else "false"
        )
        cfg.set(
            "anonymization",
            "mask_addresses",
            "true" if values.get("mask_addresses") else "false",
        )
        cfg.set(
            "anonymization",
            "mask_financial_and_admin_ids",
            "true" if values.get("mask_financial_and_admin_ids") else "false",
        )
        cfg.set(
            "anonymization", "mask_urls", "true" if values.get("mask_urls") else "false"
        )
        cfg.set(
            "anonymization",
            "visual_pdf_redaction",
            "true" if values.get("visual_pdf_redaction") else "false",
        )
        cfg.set(
            "anonymization",
            "clean_metadata_before_export",
            "true" if values.get("clean_metadata_before_export", True) else "false",
        )
        cfg.set(
            "anonymizer",
            "extra_locations",
            str(values.get("extra_locations") or "").strip(),
        )
        cfg.set(
            "extraction", "enable_ocr", "true" if values.get("enable_ocr") else "false"
        )
        cfg.set(
            "extraction",
            "enable_audio",
            "true" if values.get("enable_audio") else "false",
        )
        cfg.set(
            "extraction",
            "enable_diarization",
            "true" if values.get("enable_diarization", True) else "false",
        )
        cfg.set("extraction", "date_from", str(values.get("date_from") or "").strip())
        cfg.set("extraction", "date_to", str(values.get("date_to") or "").strip())
        wm: str = str(values.get("whisper_model") or "base").strip()
        cfg.set(
            "extraction",
            "whisper_model",
            wm if wm in WorkspaceSettingsManager.WHISPER_MODELS else "base",
        )
        with open(ini_path, "w", encoding="utf-8") as f_out:
            cfg.write(f_out)


class WorkspaceSettingsDialog(tk.Toplevel):
    """Fenêtre modale permettant de configurer les paramètres du dossier actif."""

    def __init__(
        self,
        parent: tk.Misc,
        ini_path: str,
        on_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        """Initialise la fenêtre modale avec dimensions adaptées au facteur de zoom."""
        super().__init__(parent)
        self.ini_path: str = ini_path
        self.on_saved = on_saved
        self.title("Paramètres du dossier actif")
        scale: float = max(1.0, float(getattr(_gw, "UI_FONT_SCALE", 1.0)))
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
            footer, text="Annuler", command=self.destroy, variant="secondary"
        ).pack(side="right")
        make_styled_button(
            footer,
            text="Enregistrer les paramètres",
            command=self._save,
            variant="primary",
        ).pack(side="right", padx=(0, 8))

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
        self.numbered_var = tk.BooleanVar(value=bool(data["numbered_placeholders"]))
        self.ssn_var = tk.BooleanVar(value=bool(data["mask_ssn"]))
        self.addr_var = tk.BooleanVar(value=bool(data["mask_addresses"]))
        self.fin_var = tk.BooleanVar(value=bool(data["mask_financial_and_admin_ids"]))
        self.url_var = tk.BooleanVar(value=bool(data["mask_urls"]))
        self.visual_pdf_var = tk.BooleanVar(value=bool(data["visual_pdf_redaction"]))
        self.clean_meta_var = tk.BooleanVar(
            value=bool(data.get("clean_metadata_before_export", True))
        )
        for var, txt in (
            (
                self.numbered_var,
                (
                    "Balises numérotées ([LIEU_01], [DATE_01]) pour désanonymisation"
                    " exacte"
                ),  # fmt: skip
            ),
            (self.ssn_var, "Masquer les numéros de Sécurité sociale (NIR)"),
            (self.addr_var, "Masquer les adresses postales et établissements"),
            (
                self.fin_var,
                "Masquer IBAN, références bancaires, CNI, plaques et dossiers",
            ),
            (self.url_var, "Masquer les liens web (URLs)"),
            (
                self.visual_pdf_var,
                "Caviardage PDF visuel irréversible (rectangles noirs sur copies PDF)",
            ),
            (
                self.clean_meta_var,
                (
                    "Nettoyer les métadonnées cachées avant export (EXIF/GPS, auteur"
                    " Word/PDF)"
                ),  # fmt: skip
            ),
        ):
            tk.Checkbutton(
                card_anon,
                text=txt,
                variable=var,
                bg=UI_COLORS["card"],
                fg=UI_COLORS["text"],
                font=("Segoe UI", 9),
            ).pack(anchor="w")

    def _build_extraction_card(self, body: tk.Frame, data: Dict[str, Any]) -> None:
        """Construit la carte des options OCR, transcription vocale et période."""
        card_ext = make_card(
            body,
            title="Extraction OCR, Audio & Période chronologique",
            accent_color="#059669",
        )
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
            text=(
                "Distinguer automatiquement les interlocuteurs (Interlocuteur_1,"
                " Interlocuteur_2...)"
            ),  # fmt: skip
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
        if self.on_saved is not None:
            self.on_saved()
        self.destroy()
