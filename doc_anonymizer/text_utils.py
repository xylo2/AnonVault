# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Utilitaires de normalisation linguistique, périodes et nettoyage pour AnonVault."""

import datetime
import os
import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Set, Tuple
from common.core_utils import SharedCoreUtils
from doc_anonymizer.text_constants import (
    FRENCH_MONTHS,
    MOJIBAKE_MAP,
    ORG_GENERIC_WORDS,
    REGEX_EMAIL,
    REGEX_PHONE,
)
from doc_anonymizer.text_markup_helpers import (
    html_fragment_to_plain_text,
    load_filter_contact_rules,
    parse_webvtt_dialogue,
)


class DocumentTextUtils:
    """Primitives de normalisation, périodes AAAA-MM et nettoyage de textes extraits."""

    MOJIBAKE_MAP: Dict[str, str] = MOJIBAKE_MAP
    ORG_GENERIC_WORDS: Set[str] = ORG_GENERIC_WORDS
    REGEX_EMAIL = REGEX_EMAIL
    REGEX_PHONE = REGEX_PHONE
    FRENCH_MONTHS: Dict[str, str] = FRENCH_MONTHS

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
        """Normalise une expression en minuscules sans accents ni ponctuation."""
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
                rf"(?<!\d)(20[0-3]\d|19\d{{2}})[/\-_.](0[1-9]|1[0-2])[/\-_.]{day2_p}"
                r"(?!\d)",
                1,
                2,
            ),
            (
                rf"(?<!\d){day_p}[/.\-](0?[1-9]|1[0-2])[/.\-](20[0-3]\d|19\d{{2}})"
                r"(?!\d)",
                2,
                1,
            ),
            (
                rf"(?:^|[_\-.\s/\\:])(20[0-3]\d)(0[1-9]|1[0-2]){day2_p}"
                r"(?=$|[_\-.\sT/\\])",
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
        """Détermine la période AAAA-MM depuis le nom, chemin, contenu ou mtime."""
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
            return list()
        prepared: str = re.sub(r"[;,]+", "~", raw_address.strip())
        prepared = re.sub(r"(?<!^)(?=\+[1-9]\d{7,}|00[1-9]\d{7,})", "~", prepared)
        result: List[str] = list()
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
        return html_fragment_to_plain_text(html_content, cls.clean_extracted_text)

    @classmethod
    def parse_teams_vtt_content(cls, content: str) -> str:
        """Convertit une transcription WebVTT Teams en dialogue horodaté."""
        return parse_webvtt_dialogue(content)

    @classmethod
    def load_filter_contacts(cls, file_path: str) -> Tuple[Dict[str, str], Set[str]]:
        """Charge un fichier de règles Cible = Alias sous forme (mapping, aliases)."""
        return load_filter_contact_rules(file_path, cls.resolve_contact_pair)
