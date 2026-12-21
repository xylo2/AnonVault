# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Extraction des premiers et derniers messages SMS d'un correspondant."""

import datetime
import os
from typing import Dict, List, Tuple
from doc_anonymizer.sms_filter_manager import SmsFilterManager
from doc_anonymizer.text_utils import DocumentTextUtils


class SmsPreviewService:
    """Extrait un échantillon chronologique des SMS/MMS d'un numéro donné."""

    @staticmethod
    def _format_timestamp_ms(raw_date: str) -> str:
        """Convertit un horodatage SMS en millisecondes en date lisible."""
        clean_d: str = (raw_date or "").strip()
        if not clean_d.isdigit():
            return "Date inconnue"
        try:
            dt = datetime.datetime.fromtimestamp(int(clean_d) / 1000.0)
            return dt.strftime("%d/%m/%Y %H:%M")
        except (OSError, OverflowError, ValueError):
            return "Date inconnue"

    @staticmethod
    def _extract_mms_text(mms_elem: object) -> str:
        """Concatène les parties texte d'un nœud <mms>."""
        parts_txt: List[str] = []
        for part in getattr(mms_elem, "findall", lambda _x: [])(".//part"):
            ct: str = str(part.attrib.get("ct") or "").lower()
            txt: str = str(part.attrib.get("text") or "").strip()
            if txt and ("text/plain" in ct or not ct):
                parts_txt.append(txt)
        return " ".join(parts_txt).strip()

    @classmethod
    def _collect_messages_from_xml(
        cls, xml_path: str, canonical_target: str
    ) -> List[Tuple[int, str, str]]:
        """Collecte les tuples (timestamp_ms, sens, corps) pour un numéro."""
        try:
            with open(xml_path, "r", encoding="utf-8", errors="ignore") as f_in:
                raw_xml: str = f_in.read()
            root = DocumentTextUtils.safe_parse_xml_fromstring(raw_xml)
        except Exception:
            return []
        collected: List[Tuple[int, str, str]] = []
        for child in root:
            tag: str = child.tag.lower()
            if tag not in {"sms", "mms"}:
                continue
            raw_addr: str = str(child.attrib.get("address") or "")
            addrs: List[str] = DocumentTextUtils.split_sms_addresses(raw_addr)
            norm_addrs: List[str] = [
                SmsFilterManager._canonical_phone(a) or a for a in addrs
            ]
            if canonical_target not in norm_addrs:
                continue
            raw_date: str = str(child.attrib.get("date") or "0")
            ts_ms: int = int(raw_date) if raw_date.isdigit() else 0
            msg_type: str = str(
                child.attrib.get("type") or child.attrib.get("msg_box") or "1"
            )
            direction: str = "Envoyé" if msg_type == "2" else "Reçu"
            body: str = (
                str(child.attrib.get("body") or "").strip()
                if tag == "sms"
                else cls._extract_mms_text(child)
            )
            if not body:
                body = "[Pièce jointe / MMS sans texte]"
            collected.append((ts_ms, direction, body))
        return collected

    @classmethod
    def load_preview_messages(
        cls, xml_files: List[str], phone: str, sample_size: int = 5
    ) -> Dict[str, object]:
        """Retourne les premiers et derniers messages échangés avec un numéro."""
        canonical: str = SmsFilterManager._canonical_phone(phone) or phone.strip()
        all_msgs: List[Tuple[int, str, str]] = []
        for xp in xml_files:
            if xp and os.path.isfile(xp):
                all_msgs.extend(cls._collect_messages_from_xml(xp, canonical))
        all_msgs.sort(key=lambda item: item[0])
        total: int = len(all_msgs)

        def _fmt(entries: List[Tuple[int, str, str]]) -> List[Dict[str, str]]:
            """Formate une tranche de messages pour l'affichage UI."""
            return [
                {
                    "date": cls._format_timestamp_ms(str(ts)),
                    "direction": direction,
                    "body": body,
                }
                for ts, direction, body in entries
            ]

        first_slice: List[Tuple[int, str, str]] = all_msgs[:sample_size]
        last_slice: List[Tuple[int, str, str]] = (
            all_msgs[-sample_size:] if total > sample_size else []
        )
        return {
            "phone": canonical,
            "total": total,
            "first": _fmt(first_slice),
            "last": _fmt(last_slice),
        }
