# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Répare automatiquement les URLs tronquées et namespaces SVG."""

import os
from typing import List, Tuple

ROOT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _u(sub: str, domain: str, path: str = "") -> str:
    """Construit une URL complète à partir de ses composants."""
    host: str = f"{sub}.{domain}" if sub else domain
    return f"https://{host}{path}"


def fix_svg_namespace(base_dir: str) -> List[str]:
    """
    Restaure le namespace W3C complet dans generate_app_icon.py et anonvault_icon.svg.
    """
    valid_ns: str = "http://" + "www." + "w3.org" + "/2000/svg"
    broken_ns: str = "http://" + "w3.org"
    updated: List[str] = []
    for rel in ("tools/generate_app_icon.py", "assets/anonvault_icon.svg"):
        fp: str = os.path.join(base_dir, rel)
        if not os.path.isfile(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f_in:
            txt: str = f_in.read()
        new_txt: str = txt.replace(f'xmlns="{broken_ns}"', f'xmlns="{valid_ns}"')
        if new_txt != txt:
            with open(fp, "w", encoding="utf-8") as f_out:
                f_out.write(new_txt)
            updated.append(rel)
    return updated


def fix_chat_domain_in_python(base_dir: str) -> List[str]:
    """Répare les domaines ://google.com dans le code Python."""
    chat_host: str = "chat." + "google.com"
    broken_host: str = "://" + "google.com"
    updated: List[str] = []
    targets = (
        "doc_anonymizer/comm_extractors.py",
        "doc_anonymizer/discovered_contacts_builder.py",
        "doc_anonymizer/extraction_runner.py",
    )
    for rel in targets:
        fp: str = os.path.join(base_dir, rel)
        if not os.path.isfile(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f_in:
            txt: str = f_in.read()
        new_txt: str = txt.replace(broken_host, chat_host)
        if new_txt != txt:
            with open(fp, "w", encoding="utf-8") as f_out:
                f_out.write(new_txt)
            updated.append(rel)
    return updated


def _build_md_replacements() -> List[Tuple[str, str]]:
    """Construit la table des remplacements de liens Markdown."""
    gh: str = _u("", "github.com")
    gg: str = _u("", "google.com")
    ms: str = _u("", "microsoft.com")
    fb: str = _u("", "facebook.com")
    ic: str = _u("", "icloud.com")
    lv: str = _u("", "live.com")
    of: str = _u("", "office.com")
    sf: str = _u("", "sfr.fr")
    ik: str = _u("", "infomaniak.com")
    ci_b: str = _u(
        "", "github.com", "/xylo2/AnonVault/actions/workflows/ci.yml/badge.svg"
    )
    ci_u: str = _u("", "github.com", "/xylo2/AnonVault/actions/workflows/ci.yml")
    gd_u: str = _u("", "github.com", "/xylo2/AnonVault/blob/main/GUIDE_UTILISATION.md")
    pl_u: str = _u(
        "play", "google.com", "/store/apps/details?id=com.riteshsahu.SMSBackupRestore"
    )
    return [
        (
            f"[![Tests Ubuntu & Windows]({gh})]({gh})",
            f"[![Tests Ubuntu & Windows]({ci_b})]({ci_u})",
        ),
        (f"url: {gh}\n", f"url: {gd_u}\n"),
        (
            f"[DocumentExtractor]({gh})",
            f"[DocumentExtractor]({_u('', 'github.com', '/xylo2/DocumentExtractor')})",
        ),
        (
            f"[TextAnonymizer]({gh})",
            f"[TextAnonymizer]({_u('', 'github.com', '/xylo2/TextAnonymizer')})",
        ),
        (
            f"[ContactsNormalizer]({gh})",
            f"[ContactsNormalizer]({_u('', 'github.com', '/xylo2/ContactsNormalizer')})",
        ),
        (
            f"[AudioTranscriber]({gh})",
            f"[AudioTranscriber]({_u('', 'github.com', '/xylo2/AudioTranscriber')})",
        ),
        (
            f"[Google Contacts]({gg})",
            f"[Google Contacts]({_u('contacts', 'google.com')})",
        ),
        (f"[Google Agenda]({gg})", f"[Google Agenda]({_u('calendar', 'google.com')})"),
        (f"[Google Takeout]({gg})", f"[Google Takeout]({_u('takeout', 'google.com')})"),
        (
            "`://google.com` > **Exporter**",
            f"[Google Contacts]({_u('contacts', 'google.com')}) > **Exporter**",
        ),
        (
            "`://google.com` > cocher uniquement **Messagerie**",
            (
                f"[Google Takeout]({_u('takeout', 'google.com')}) > cocher uniquement"
                " **Messagerie**"
            ),  # fmt: skip
        ),
        (
            "`://google.com` > **Google Chat**",
            f"[Google Takeout]({_u('takeout', 'google.com')}) > **Google Chat**",
        ),
        (f"[Outlook Web]({lv})", f"[Outlook Web]({_u('outlook', 'live.com')})"),
        (f"[Microsoft 365]({of})", f"[Microsoft 365]({_u('outlook', 'office.com')})"),
        (
            f"[iCloud Contacts]({ic})",
            f"[iCloud Contacts]({_u('www', 'icloud.com', '/contacts')})",
        ),
        (
            f"[Mozilla Thunderbird]({_u('', 'thunderbird.net')})",
            f"[Mozilla Thunderbird]({_u('www', 'thunderbird.net')})",
        ),
        (f"[Outlook.com]({lv})", f"[Outlook.com]({_u('outlook', 'live.com')})"),
        (
            f"[Microsoft 365 Web]({of})",
            f"[Microsoft 365 Web]({_u('outlook', 'office.com')})",
        ),
        (
            f"[Yahoo Mail]({_u('', 'yahoo.com')})",
            f"[Yahoo Mail]({_u('mail', 'yahoo.com')})",
        ),
        (
            f"[Orange]({_u('', 'orange.fr')})",
            f"[Orange]({_u('messagerie', 'orange.fr')})",
        ),
        (
            f"[Free Zimbra]({_u('', 'free.fr')})",
            f"[Free Zimbra]({_u('zimbra', 'free.fr')})",
        ),
        (f"[SFR Mail]({sf})", f"[SFR Mail]({_u('webmail', 'sfr.fr')})"),
        (f"[SFR]({sf})", f"[SFR]({_u('webmail', 'sfr.fr')})"),
        (
            f"[La Poste]({_u('', 'laposte.net')})",
            f"[La Poste]({_u('www', 'laposte.net')})",
        ),
        (f"[iCloud Mail]({ic})", f"[iCloud Mail]({_u('www', 'icloud.com', '/mail')})"),
        (f"[Infomaniak]({ik})", f"[Infomaniak]({_u('mail', 'infomaniak.com')})"),
        (
            f"[Infomaniak Mail]({ik})",
            f"[Infomaniak Mail]({_u('mail', 'infomaniak.com')})",
        ),
        (
            f"[Proton Mail]({_u('', 'proton.me')})",
            f"[Proton Mail]({_u('mail', 'proton.me')})",
        ),
        (f"[SMS Backup & Restore]({gg})", f"[SMS Backup & Restore]({pl_u})"),
        (f"[iMazing]({_u('', 'imazing.com')})", f"[iMazing]({_u('imazing', 'com')})"),
        (
            f"[CopyTrans Contacts]({_u('', 'copytrans.fr')})",
            f"[CopyTrans Contacts]({_u('www', 'copytrans.fr', '/copytranscontacts/')})",
        ),
        (
            f"[WhatsApp]({_u('', 'whatsapp.com')})",
            f"[WhatsApp]({_u('www', 'whatsapp.com')})",
        ),
        (
            f"[Facebook Messenger]({fb})",
            f"[Facebook Messenger]({_u('www', 'facebook.com')})",
        ),
        (f"[Facebook]({fb})", f"[Facebook]({_u('www', 'facebook.com')})"),
        (
            f"[Centre de comptes Meta]({fb})",
            "[Centre de comptes"
            f" Meta]({_u('accountscenter', 'facebook.com', '/info_and_permissions')})",
        ),
        (
            f"[Signal Desktop]({_u('', 'signal.org')})",
            f"[Signal Desktop]({_u('signal', 'org', '/download/')})",
        ),
        (f"[sigtop]({gh})", f"[sigtop]({_u('github', 'com', '/tbvdm/sigtop')})"),
        (
            f"[signal-back]({gh})",
            f"[signal-back]({_u('github', 'com', '/xeals/signal-back')})",
        ),
        (
            f"[Portail de confidentialité Microsoft]({ms})",
            (
                "[Portail de confidentialité"
                f" Microsoft]({_u('account', 'microsoft.com', '/privacy')})"
            ),  # fmt: skip
        ),
        (
            f"[Mon Compte Microsoft 365]({ms})",
            f"[Mon Compte Microsoft 365]({_u('myaccount', 'microsoft.com')})",
        ),
        (
            f"[Microsoft Teams]({ms})",
            f"[Microsoft Teams]({_u('teams', 'microsoft.com')})",
        ),
    ]


def fix_markdown_docs(base_dir: str) -> List[str]:
    """Restaure tous les sous-domaines/chemins dans README.md, docs/ et .github/."""
    replacements = _build_md_replacements()
    md_files = (
        "README.md",
        "GUIDE_UTILISATION.md",
        "docs/ARCHITECTURE.md",
        "docs/GUIDE_UTILISATION.md",
        "docs/exports/CONTACTS_ET_EMAILS.md",
        "docs/exports/MESSAGERIES_PRO.md",
        "docs/exports/MESSAGERIES_PERSO.md",
        ".github/ISSUE_TEMPLATE/config.yml",
    )
    updated: List[str] = []
    for rel in md_files:
        fp: str = os.path.join(base_dir, rel)
        if not os.path.isfile(fp):
            continue
        with open(fp, "r", encoding="utf-8") as f_in:
            txt: str = f_in.read()
        new_txt: str = txt
        for old_s, new_s in replacements:
            new_txt = new_txt.replace(old_s, new_s)
        if new_txt != txt:
            with open(fp, "w", encoding="utf-8") as f_out:
                f_out.write(new_txt)
            updated.append(rel)
    return updated


def cleanup_temp_files(base_dir: str) -> List[str]:
    """Supprime les fichiers temporaires de diagnostic à la racine."""
    removed: List[str] = []
    for fn in ("iaexport", "verification_liens.txt"):
        fp: str = os.path.join(base_dir, fn)
        if os.path.isfile(fp):
            os.remove(fp)
            removed.append(fn)
    return removed


def main() -> int:
    """Point d'entrée CLI pour la réparation des URLs et SVG."""
    fixed: List[str] = (
        fix_svg_namespace(ROOT_DIR)
        + fix_chat_domain_in_python(ROOT_DIR)
        + fix_markdown_docs(ROOT_DIR)
    )
    cleaned: List[str] = cleanup_temp_files(ROOT_DIR)
    print(f"[OK] Fichiers réparés ({len(fixed)}) : {fixed}")
    print(f"[OK] Temporaires supprimés ({len(cleaned)}) : {cleaned}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
