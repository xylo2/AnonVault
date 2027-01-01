# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Fenêtre modale dédiée aux guides pas-à-pas d'export par service."""

import re
import tkinter as tk
from typing import List, Tuple
import webbrowser
from desktop_app_kit import (
    UI_COLORS,
    make_styled_button,
    register_scalable_font,
    scaled_size,
)


def build_service_url(sub: str, domain: str, path: str = "") -> str:
    """Construit une URL HTTPS lisible à partir de ses composants."""
    host: str = f"{sub}.{domain}" if sub else domain
    return f"https://{host}{path}"


_SMS_URL: str = build_service_url(
    "play", "google.com", "/store/apps/details?id=com.riteshsahu.SMSBackupRestore"
)
_FB_URL: str = build_service_url(
    "accountscenter", "facebook.com", "/info_and_permissions"
)


class ExportGuideDialog(tk.Toplevel):
    """Fenêtre modale dédiée aux guides pas-à-pas d'export par service."""

    URL_RE = re.compile(r"https://[^\s)\]>]+")

    TABS: List[Tuple[str, str]] = [
        (
            "Agenda (.ics)",
            "EXPORTER VOTRE AGENDA EN FICHIER .ICS\n\n"
            f"• Google Agenda ({build_service_url('calendar', 'google.com')}) :\n"
            "  1. Ouvrez Google Agenda > icône Engrenage > « Paramètres ».\n"
            "  2. Menu de gauche > « Importer et exporter » > « Exporter ».\n"
            "  3. Décompressez le .zip et référencez le fichier .ics.\n"
            "  - Alternative via Google Takeout"
            f" ({build_service_url('takeout', 'google.com')}) : "
            "Tout désélectionner > cochez « Agenda » > décompressez le .zip >"
            " fichiers .ics.\n\n"
            "• Microsoft Outlook & Apple Calendrier :\n"
            "  Menu « Fichier » > « Enregistrer le calendrier » au format .ics.",
        ),
        (
            "Contacts (.csv / .vcf)",
            "EXPORTER VOS CONTACTS (GOOGLE, IPHONE, OUTLOOK, THUNDERBIRD)\n\n"
            f"• Google Contacts ({build_service_url('contacts', 'google.com')} —"
            " recommandé) :\n"
            "  Menu gauche > « Exporter » > « Tous les contacts » > « CSV Google ».\n"
            "  - Alternative via Google Takeout"
            f" ({build_service_url('takeout', 'google.com')}) : "
            "Tout désélectionner > cochez « Contacts » (format CSV ou vCard .vcf)"
            " > décompressez le .zip.\n\n"
            "• Apple iPhone / iPad (iOS 16+) & iCloud"
            f" ({build_service_url('www', 'icloud.com', '/contacts')}) :\n"
            "  - iPhone : Contacts > « < Listes » > appui long « Tous les contacts"
            " » > « Exporter » (.vcf).\n"
            "  - iCloud Web : Ctrl+A > Roue dentée > « Exporter vCard » (.vcf).\n\n"
            "• Microsoft Outlook & Thunderbird"
            f" ({build_service_url('www', 'thunderbird.net')}) :\n"
            f"  - Outlook Web ({build_service_url('outlook', 'live.com')}) : Personnes"
            " > « Gérer les contacts » > « Exporter » (.csv).\n"
            "  - Outlook Classique : Fichier > Ouvrir et exporter >"
            " Importer/Exporter > Exporter en CSV.\n"
            "  - Thunderbird : Carnet d'adresses > clic droit > Exporter en vCard"
            " (.vcf).",
        ),
        (
            "E-mails (.pst / .mbox / .eml)",
            "EXPORTER TOUTE SA MESSAGERIE OU UNE SÉLECTION FILTRÉE\n\n"
            "• Client lourd Outlook Classique (Windows / Mac — recommandé) :\n"
            "  - Archive complète ou filtrée (.pst / .ost) : Fichier > Ouvrir et"
            " exporter > Importer/Exporter > Exporter des données vers un fichier"
            " > Fichier de données Outlook (.pst) (cliquez sur « Filtrer... » pour"
            " restreindre). Le .pst ou .ost est lu directement par AnonVault.\n"
            "  - Sélection unitaire (.msg) : filtrez via la recherche Outlook et"
            " glissez les mails dans un dossier PC (fichiers .msg lus directement"
            " par AnonVault).\n\n"
            f"• Gmail via Google Takeout ({build_service_url('takeout', 'google.com')})"
            " :\n"
            "  Tout désélectionner > cochez « Messagerie (Gmail) » (ou un libellé"
            " ciblé via « Toutes les données des messages incluses ») > décompressez"
            " le .zip > référencez le .mbox.\n\n"
            "• Outlook.com / Microsoft 365 Web"
            f" ({build_service_url('outlook', 'live.com')}) :\n"
            "  - Unitaire (.eml) : ouvrez le message > « ... » > « Télécharger ».\n"
            "  - Boîte complète (.pst) : Engrenage > Général > Confidentialité et"
            " données > Exporter la boîte.\n\n"
            "• Autres fournisseurs (Yahoo, Orange, Free, SFR, La Poste, Proton,"
            " iCloud, Infomaniak) :\n"
            "  - Méthode universelle IMAP : installez Thunderbird"
            f" ({build_service_url('www', 'thunderbird.net')}), filtrez les mails"
            " utiles > clic droit > Enregistrer sous (.eml) ou récupérez le .mbox.\n"
            "  - Exports directs : Proton Mail"
            f" ({build_service_url('proton', 'me', '/mail')}), Free Zimbra"
            f" ({build_service_url('zimbra', 'free.fr')}), Infomaniak"
            f" ({build_service_url('mail', 'infomaniak.com')}).",
        ),
        (
            "SMS (.xml / .csv)",
            "EXPORTER VOS SMS & MMS (ANDROID & IPHONE)\n\n"
            "• Sur Android (gratuit, recommandé) :\n"
            f"  1. Installez « SMS Backup & Restore » ({_SMS_URL}).\n"
            "  2. « Configurer une sauvegarde » > activez « Messages » > «"
            " Sauvegarder maintenant » (.xml).\n\n"
            "• Sur iPhone / iPad :\n"
            f"  Utilisez iMazing ({build_service_url('imazing', 'com')}) ou CopyTrans"
            " Contacts"
            f" ({build_service_url('www', 'copytrans.fr', '/copytranscontacts/')})"
            " > Exporter en CSV/PDF.",
        ),
        (
            "Chats & Visios",
            "EXPORTER VOS MESSAGERIES (WHATSAPP, GOOGLE CHAT, TEAMS, MESSENGER,"
            " SIGNAL)\n\n"
            f"• WhatsApp ({build_service_url('www', 'whatsapp.com')}) : Discussion >"
            " Menu > « Exporter discussion » (dézippez le .zip).\n"
            "• Google Chat via Google Takeout"
            f" ({build_service_url('takeout', 'google.com')}) : Tout désélectionner"
            " > cochez « Google Chat » > dézippez > dossier « Groups/ ».\n"
            "• Microsoft Teams"
            f" ({build_service_url('account', 'microsoft.com', '/privacy')}) :"
            " Discussions (.json) ou réunions"
            f" ({build_service_url('teams', 'microsoft.com')}, .vtt).\n"
            f"• Facebook Messenger ({_FB_URL}) : Télécharger vos informations"
            " > Messages (JSON).\n"
            f"• Signal ({build_service_url('signal', 'org')}) : Export JSON via «"
            " signal-back »"
            f" ({build_service_url('github', 'com', '/xeals/signal-back')},"
            " Android) ou « sigtop »"
            f" ({build_service_url('github', 'com', '/tbvdm/sigtop')}, Desktop).",
        ),
    ]

    def __init__(self, parent: tk.Misc, initial_tab: int = 0) -> None:
        """Initialise la fenêtre modale du guide d'exportation."""
        super().__init__(parent)
        self.title("Guide pas-à-pas — Comment exporter vos données ?")
        self.geometry("960x600")
        self.minsize(780, 480)
        self.configure(bg=UI_COLORS["bg"])
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._build_guide_widgets()
        self.select_tab(max(0, min(initial_tab, len(self.TABS) - 1)))

    def _build_guide_tab_bar(self) -> None:
        """Construit la rangée d'onglets cliquables par service."""
        tab_bar = tk.Frame(self, bg="#e2e8f0", padx=12, pady=8)
        tab_bar.pack(fill="x")
        self._tab_btns: List[tk.Button] = []
        for idx, (lbl, _) in enumerate(self.TABS):
            btn = tk.Button(
                tab_bar,
                text=lbl,
                relief="flat",
                bd=0,
                padx=10,
                pady=6,
                cursor="hand2",
                font=("Segoe UI", scaled_size(9), "bold"),
                command=lambda i=idx: self.select_tab(i),
            )
            register_scalable_font(btn, "Segoe UI", 9, "bold")
            btn.pack(side="left", padx=(0, 4))
            self._tab_btns.append(btn)

    def _build_guide_widgets(self) -> None:
        """Construit l'en-tête, les onglets de services et la zone texte."""
        hdr = tk.Frame(self, bg=UI_COLORS["sidebar"], padx=18, pady=12)
        hdr.pack(fill="x")
        lbl_h = tk.Label(
            hdr,
            text="Comment exporter vos fichiers depuis chaque service (cliquez sur"
            " les liens bleus) :",
            bg=UI_COLORS["sidebar"],
            fg="#ffffff",
            font=("Segoe UI", scaled_size(11), "bold"),
        )
        lbl_h.pack(anchor="w")
        register_scalable_font(lbl_h, "Segoe UI", 11, "bold")
        self._build_guide_tab_bar()
        body = tk.Frame(self, bg=UI_COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        self.txt_guide = tk.Text(
            body,
            wrap="word",
            font=("Segoe UI", scaled_size(10)),
            bg="#ffffff",
            fg=UI_COLORS["text"],
            relief="solid",
            bd=1,
            padx=16,
            pady=14,
        )
        self.txt_guide.pack(fill="both", expand=True)
        register_scalable_font(self.txt_guide, "Segoe UI", 10, "normal")
        footer = tk.Frame(self, bg=UI_COLORS["bg"], padx=18, pady=10)
        footer.pack(fill="x")
        make_styled_button(
            footer, text="Fermer", command=self.destroy, variant="primary"
        ).pack(side="right")

    def _insert_with_clickable_links(self, content: str) -> None:
        """Insère le texte du guide en rendant chaque URL cliquable."""
        pos: int = 0
        for idx, match in enumerate(self.URL_RE.finditer(content)):
            if match.start() > pos:
                self.txt_guide.insert("end", content[pos : match.start()])
            url: str = match.group(0).rstrip(".,;:")
            tag_name: str = f"link_{idx}"
            self.txt_guide.tag_configure(tag_name, foreground="#2563eb", underline=True)
            self.txt_guide.tag_bind(
                tag_name, "<Enter>", lambda _e: self.txt_guide.configure(cursor="hand2")
            )
            self.txt_guide.tag_bind(
                tag_name, "<Leave>", lambda _e: self.txt_guide.configure(cursor="xterm")
            )
            self.txt_guide.tag_bind(
                tag_name, "<Button-1>", lambda _e, u=url: webbrowser.open(u)
            )
            self.txt_guide.insert("end", url, (tag_name,))
            pos = match.start() + len(url)
        if pos < len(content):
            self.txt_guide.insert("end", content[pos:])

    def select_tab(self, idx: int) -> None:
        """Active l'onglet sélectionné et affiche son contenu."""
        for i, btn in enumerate(self._tab_btns):
            active: bool = i == idx
            btn.configure(
                bg=UI_COLORS["tab_active_bg"] if active else "#ffffff",
                fg="#ffffff" if active else UI_COLORS["text"],
            )
        _, content = self.TABS[idx]
        self.txt_guide.configure(state="normal")
        self.txt_guide.delete("1.0", "end")
        self._insert_with_clickable_links(content)
        self.txt_guide.configure(state="disabled")
