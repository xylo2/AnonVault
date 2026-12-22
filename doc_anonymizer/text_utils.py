# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Utilitaires de normalisation linguistique, périodes et nettoyage pour AnonVault."""

import datetime
import html as html_lib
import os
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set, Tuple
from common.core_utils import SharedCoreUtils


class DocumentTextUtils:
    """Primitives de normalisation, périodes AAAA-MM et nettoyage de textes extraits."""

    MOJIBAKE_MAP: Dict[str, str] = {
        "Ã©": "é",
        "Ã¨": "è",
        "Ãª": "ê",
        "Ã«": "ë",
        "Ã ": "à",
        "Ã¢": "â",
        "Ã¤": "ä",
        "Ã®": "î",
        "Ã¯": "ï",
        "Ã´": "ô",
        "Ã¶": "ö",
        "Ã¹": "ù",
        "Ã»": "û",
        "Ã¼": "ü",
        "Ã§": "ç",
        "Ã‰": "É",
        "Ãˆ": "È",
        "ÃŠ": "Ê",
        "Ã€": "À",
        "Ã‡": "Ç",
        "â€™": "'",
        "â€œ": '"',
        "â€\x9d": '"',
        "â€“": "-",
        "â€”": "-",
        "Â ": " ",
        "Å“": "œ",
        "Å’": "Œ",
    }

    ORG_GENERIC_WORDS: Set[str] = {
        "association",
        "societe",
        "entreprise",
        "cabinet",
        "groupe",
        "agence",
        "institut",
        "fondation",
        "syndicat",
        "federation",
        "comite",
        "conseil",
        "centre",
        "service",
        "direction",
        "departement",
        "region",
        "mairie",
        "prefecture",
        "tribunal",
        "cour",
        "ministere",
        "universite",
        "ecole",
        "college",
        "lycee",
        "creche",
        "hopital",
        "clinique",
        "laboratoire",
        "pharmacie",
        "banque",
        "assurance",
        "mutuelle",
        "caisse",
        "urssaf",
        "acoss",
        "cpam",
        "caf",
        "carsat",
        "france",
        "paris",
        "lyon",
        "marseille",
        "sarl",
        "sas",
        "sa",
        "eurl",
        "sci",
        "selarl",
        "scp",
        "scm",
        "gie",
        "gip",
        "accueil",
        "contact",
        "secretariat",
        "administration",
        "support",
        "client",
        "clients",
        "presse",
        "communication",
        "marketing",
        "commercial",
        "recrutement",
        "rh",
        "drh",
        "cse",
        "comptabilite",
        "facturation",
        "commande",
        "livraison",
        "atelier",
        "boutique",
        "magasin",
        "restaurant",
        "brasserie",
        "boulangerie",
        "menuiserie",
        "isolation",
        "toiture",
        "batiment",
        "immobilier",
        "tourisme",
        "cuisine",
        "recettes",
        "blog",
        "bio",
        "marketplace",
        "amazon",
    }

    REGEX_EMAIL = re.compile(
        (
            r"(?<!\d:)(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z"
            r"]{2,}\b"  # fmt: skip
        )
    )
    REGEX_PHONE = re.compile(
        r"(?<![\d.])(?:"
        r"(?:\+33|0033)\s*[1-9](?:[\s.\-/,]*\d){8}"
        r"|0\s*[1-9](?:[\s.\-/,]*\d){8}"
        r"|(?:\+|00)(?!33\b)[1-9]\d{0,2}(?:[\s.\-()/,]*\d){6,12}"
        r")(?!(?:\s*\d))"
    )
    FRENCH_MONTHS: Dict[str, str] = {
        "janvier": "01",
        "janv": "01",
        "jan": "01",
        "fevrier": "02",
        "fevr": "02",
        "feb": "02",
        "mars": "03",
        "mar": "03",
        "avril": "04",
        "avr": "04",
        "apr": "04",
        "mai": "05",
        "may": "05",
        "juin": "06",
        "jun": "06",
        "juillet": "07",
        "juil": "07",
        "jul": "07",
        "aout": "08",
        "aug": "08",
        "septembre": "09",
        "sept": "09",
        "sep": "09",
        "octobre": "10",
        "oct": "10",
        "novembre": "11",
        "nov": "11",
        "decembre": "12",
        "dec": "12",
    }

    @classmethod
    def repair_mojibake(cls, text: str) -> str:
        """Corrige les séquences UTF-8 mal décodées en Latin-1/Windows-1252."""
        if not text or not any(m in text for m in ("Ã", "â€", "Å", "Â ")):
            return text
        res: str = text
        for broken, fixed in cls.MOJIBAKE_MAP.items():
            if broken in res:
                res = res.replace(broken, fixed)
        return res

    @classmethod
    def clean_extracted_text(cls, text: str) -> str:
        """Nettoie les caractères de contrôle, espaces insécables et sauts de ligne."""
        if not text:
            return ""
        cleaned: str = (
            cls.repair_mojibake(text).replace("\r\n", "\n").replace("\r", "\n")
        )
        cleaned = (
            cleaned.replace("\u00a0", " ").replace("\u202f", " ").replace("\ufeff", "")
        )
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)
        cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
        return re.sub(r"\n{4,}", "\n\n\n", cleaned).strip()

    @staticmethod
    def normalize_word(word: str) -> str:
        """
        Normalise une expression en minuscules sans accents ni ponctuation externe.
        """
        if not word:
            return ""
        no_acc: str = SharedCoreUtils.strip_accents(word.strip().lower())
        no_acc = re.sub(r"^[^a-z0-9]+|[^a-z0-9]+$", "", no_acc)
        return re.sub(r"\s+", " ", no_acc).strip()

    @classmethod
    def detect_period_in_text(cls, text: str) -> Optional[str]:
        """Détecte une période AAAA-MM en privilégiant les dates complètes."""
        if not text:
            return None
        sample: str = text[:4000]
        day_p: str = r"(?:0?[1-9]|1\d|2\d|3[01])"
        day2_p: str = r"(?:0[1-9]|1\d|2\d|3[01])"
        patterns = (
            (
                rf"(?<!\d)(20[0-3]\d|19\d{{2}})[/\-_.](0[1-9]|1[0-2])[/\-_.]{day2_p}(?!\d)",
                1,
                2,
            ),
            (
                rf"(?<!\d){day_p}[/.\-](0?[1-9]|1[0-2])[/.\-](20[0-3]\d|19\d{{2}})(?!\d)",
                2,
                1,
            ),
            (
                rf"(?:^|[_\-.\s/\\:])(20[0-3]\d)(0[1-9]|1[0-2]){day2_p}(?=$|[_\-.\sT/\\])",
                1,
                2,
            ),
            (r"(?<!\d)(20[0-3]\d|19\d{2})[/\-_.](0[1-9]|1[0-2])(?!\d)", 1, 2),
        )
        for rx, y_idx, m_idx in patterns:
            m = re.search(rx, sample)
            if m:
                return f"{m.group(y_idx)}-{int(m.group(m_idx)):02d}"
        m_month = re.search(
            r"\b(" + "|".join(cls.FRENCH_MONTHS.keys()) + r")\s+(20[0-3]\d|19\d{2})\b",
            cls.normalize_word(sample),
        )
        if m_month and cls.FRENCH_MONTHS.get(m_month.group(1)):
            return f"{m_month.group(2)}-{cls.FRENCH_MONTHS[m_month.group(1)]}"
        return None

    @staticmethod
    def normalize_identifier(identifier: str) -> str:
        """Normalise un e-mail (sans suffixe +alias) ou un identifiant brut."""
        if not identifier:
            return ""
        cleaned: str = identifier.strip().lower()
        return (
            SharedCoreUtils.normalize_email_alias(cleaned, lowercase=True)
            if "@" in cleaned
            else cleaned
        )

    @staticmethod
    def _normalize_fr_phone(raw_phone: str) -> str:
        """Normalise un numéro français au format 0XXXXXXXXX."""
        return SharedCoreUtils.normalize_fr_phone(raw_phone)

    @classmethod
    def normalize_any_phone(cls, raw_phone: str) -> str:
        """Normalise un numéro français ou international (+CCXXXXXXXX)."""
        compact: str = re.sub(
            r"[\s\u00a0\u202f.\-()/,]+", "", (raw_phone or "").lstrip("* ").strip()
        )
        fr: str = cls._normalize_fr_phone(compact)
        if fr:
            return fr
        if compact.startswith("00") and len(compact) > 6 and compact[2:].isdigit():
            compact = "+" + compact[2:]
        return (
            compact
            if (
                compact.startswith("+")
                and 8 <= len(compact) <= 16
                and compact[1:].isdigit()
            )
            else ""
        )

    @staticmethod
    def sanitize_filename_component(name: str, max_len: int = 80) -> str:
        """Nettoie un segment de nom de fichier pour Windows et Unix."""
        cleaned: str = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name or "").strip(" .")
        return (cleaned[:max_len].strip(" .")) or "document"

    @classmethod
    def sanitize_filename(cls, name: str, max_len: int = 80) -> str:
        """Alias vers sanitize_filename_component."""
        return cls.sanitize_filename_component(name, max_len=max_len)

    @staticmethod
    def atomic_write_text(file_path: str, content: str) -> None:
        """Écrit atomiquement un fichier texte via SharedCoreUtils."""
        SharedCoreUtils.atomic_write_text(file_path, content)

    @staticmethod
    def period_from_timestamp(ts: float) -> str:
        """Convertit un timestamp Unix en période AAAA-MM."""
        try:
            dt = datetime.datetime.fromtimestamp(ts)
            if 1990 <= dt.year <= 2035:
                return f"{dt.year:04d}-{dt.month:02d}"
        except (OSError, OverflowError, ValueError):
            pass
        return "Date_Inconnue"

    @classmethod
    def resolve_file_period(
        cls, content: str, filename: str = "", file_path: str = ""
    ) -> str:
        """
        Détermine la période AAAA-MM depuis le nom, le chemin, le contenu ou le mtime.
        """
        for cand in (filename, file_path, content):
            period: Optional[str] = cls.detect_period_in_text(cand)
            if period:
                return period
        if file_path and os.path.exists(file_path):
            try:
                return cls.period_from_timestamp(os.path.getmtime(file_path))
            except OSError:
                pass
        return "Date_Inconnue"

    @staticmethod
    def safe_parse_xml_fromstring(xml_content: str) -> ET.Element:
        """Parse une chaîne XML en rejetant les déclarations DOCTYPE/ENTITY (XXE)."""
        if re.search(r"(?i)<!\s*(?:DOCTYPE|ENTITY)\b", xml_content or ""):
            raise ValueError(
                "Déclaration DOCTYPE/ENTITY interdite dans le flux XML (XXE)."
            )
        return ET.fromstring(xml_content)

    @classmethod
    def split_sms_addresses(cls, raw_address: str) -> List[str]:
        """Découpe et normalise une liste d'adresses SMS/MMS groupées."""
        if not raw_address:
            return []
        prepared: str = re.sub(r"[;,]+", "~", raw_address.strip())
        prepared = re.sub(r"(?<!^)(?=\+[1-9]\d{7,}|00[1-9]\d{7,})", "~", prepared)
        result: List[str] = []
        for tok in (t.strip() for t in prepared.split("~") if t.strip()):
            val: str = cls.normalize_any_phone(tok) or (
                cls.normalize_identifier(tok) if "@" in tok else tok
            )
            if val and val not in result:
                result.append(val)
        return result

    @classmethod
    def is_contact_identifier(cls, value: str) -> bool:
        """Indique si la valeur est un e-mail ou un numéro de téléphone."""
        s: str = (value or "").strip()
        return bool(s) and (
            ("@" in s and bool(cls.REGEX_EMAIL.search(s)))
            or bool(cls.normalize_any_phone(s))
        )

    @classmethod
    def resolve_contact_pair(cls, left: str, right: str) -> Tuple[str, str, str]:
        """Ordonne une règle en (cible, alias, identifiant_normalisé)."""
        l_c, r_c = left.strip(), right.strip()
        target, alias = (
            (r_c, l_c)
            if (cls.is_contact_identifier(r_c) and not cls.is_contact_identifier(l_c))
            else (l_c, r_c)
        )
        norm_id: str = (
            cls.normalize_identifier(target)
            if "@" in target
            else (cls.normalize_any_phone(target) or cls.normalize_word(target))
        )
        return target, alias, norm_id

    @classmethod
    def mask_identifiers_in_filename(
        cls, filename: str, contact_map: Dict[str, str]
    ) -> str:
        """Remplace e-mails et téléphones présents dans un nom de fichier."""
        if not filename:
            return filename
        res: str = cls.REGEX_EMAIL.sub(
            lambda m: contact_map.get(
                cls.normalize_identifier(m.group(0)), "EMAIL_MASQUE"
            ),
            filename,
        )
        return cls.REGEX_PHONE.sub(
            lambda m: contact_map.get(
                cls.normalize_any_phone(m.group(0)), "TEL_MASQUE"
            ),
            res,
        )

    @classmethod
    def html_to_plain_text(cls, html_content: str) -> str:
        """Convertit un fragment HTML Teams/Messenger en texte brut lisible."""
        if not html_content:
            return ""

        def _preserve_at(m: re.Match) -> str:
            """Préserve l'adresse e-mail d'une mention <at>."""
            attrs, inner = m.group(1) or "", m.group(2) or ""
            m_mail = re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", attrs)
            return f"@{inner} ({m_mail.group(0)})" if m_mail else f"@{inner}"

        txt: str = re.sub(r"(?is)<at\b([^>]*)>(.*?)</at>", _preserve_at, html_content)
        txt = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", txt)
        txt = re.sub(r"(?i)<br\s*/?>", "\n", txt)
        txt = re.sub(r"(?i)</(?:p|div|li|tr|h[1-6])>", "\n", txt)
        return cls.clean_extracted_text(html_lib.unescape(re.sub(r"<[^>]+>", " ", txt)))

    @classmethod
    def parse_teams_vtt_content(cls, content: str) -> str:
        """Convertit une transcription WebVTT Teams en dialogue horodaté."""
        if not content:
            return ""
        lines: List[str] = []
        cur_ts: str = ""
        for raw_ln in content.splitlines():
            ln: str = raw_ln.strip()
            if not ln or ln == "WEBVTT" or ln.isdigit():
                continue
            if "-->" in ln:
                start_s: str = next(iter(ln.split("-->", 1)), "").strip()
                parts: List[str] = next(iter(re.split(r"[.,]", start_s)), "").split(":")
                it_p = iter(parts)
                if len(parts) == 2:
                    cur_ts = f"00:{next(it_p).zfill(2)}:{next(it_p).zfill(2)}"
                elif len(parts) == 3:
                    cur_ts = f"{next(it_p).zfill(2)}:{next(it_p).zfill(2)}:{next(it_p).zfill(2)}"
                else:
                    cur_ts = ""
                continue
            v_m = re.match(r"^<v\s+([^>]+)>(.*?)(?:</v>)?$", ln)
            prefix: str = f"[{cur_ts}] " if cur_ts else ""
            if v_m:
                lines.append(
                    (
                        f"{prefix}{v_m.group(1).strip()} :"
                        f" {re.sub(r'<[^>]+>', '', v_m.group(2)).strip()}"  # fmt: skip
                    )
                )
            elif clean_msg := re.sub(r"<[^>]+>", "", ln).strip():
                lines.append(f"{prefix}{clean_msg}")
        return "\n".join(lines)

    @classmethod
    def load_filter_contacts(cls, file_path: str) -> Tuple[Dict[str, str], Set[str]]:
        """Charge un fichier de règles Cible = Alias sous forme (mapping, aliases)."""
        mapping: Dict[str, str] = {}
        aliases: Set[str] = set()
        if not file_path:
            return mapping, aliases
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f_in:
                for raw_ln in f_in:
                    ln: str = raw_ln.strip()
                    if ln and not ln.startswith("#") and "=" in ln:
                        k_raw, v_alias, norm_id = cls.resolve_contact_pair(
                            *ln.split("=", 1)
                        )
                        if k_raw and v_alias:
                            aliases.add(v_alias)
                            if norm_id:
                                mapping[norm_id] = v_alias
        except OSError:
            pass
        return mapping, aliases
