# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Validation et filtrage chronologique par plage de dates (Du ... au ...)."""

import calendar
import datetime
import re
from typing import Optional


class DateRangeFilter:
    """Encapsule une plage chronologique [date_from, date_to] inclusive."""

    def __init__(self, date_from: str = "", date_to: str = "") -> None:
        """Initialise la plage depuis deux chaînes JJ/MM/AAAA, AAAA-MM-JJ ou AAAA-MM."""
        self.raw_from: str = (date_from or "").strip()
        self.raw_to: str = (date_to or "").strip()
        self.start_date: Optional[datetime.date] = self.parse_bound_date(
            self.raw_from, is_end=False
        )
        self.end_date: Optional[datetime.date] = self.parse_bound_date(
            self.raw_to, is_end=True
        )

    @property
    def is_active(self) -> bool:
        """Indique si au moins une borne de date valide est définie."""
        return self.start_date is not None or self.end_date is not None

    @staticmethod
    def parse_bound_date(
        raw_val: str, is_end: bool = False
    ) -> Optional[datetime.date]:
        """Convertit une saisie utilisateur en datetime.date (début ou fin de mois)."""
        clean: str = (raw_val or "").strip()
        if not clean:
            return None
        try:
            m_iso = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})[/\-.](\d{1,2})", clean)
            if m_iso:
                return datetime.date(
                    int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
                )
            m_fr = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", clean)
            if m_fr:
                return datetime.date(
                    int(m_fr.group(3)), int(m_fr.group(2)), int(m_fr.group(1))
                )
            m_ym = re.fullmatch(r"(\d{4})[/\-.](\d{1,2})", clean)
            if m_ym:
                year, month = int(m_ym.group(1)), int(m_ym.group(2))
                last_d: int = calendar.monthrange(year, month)[1]
                return datetime.date(year, month, last_d if is_end else 1)
        except ValueError:
            return None
        return None

    def matches_period(self, period_str: str) -> bool:
        """Vérifie si une période 'AAAA-MM' ou 'AAAA-MM-JJ' croise la plage active."""
        if not self.is_active:
            return True
        clean: str = (period_str or "").strip()
        if not clean or clean in {"Date_Inconnue", "0000-00", "Date non précisée"}:
            return True
        p_start = self.parse_bound_date(clean, is_end=False)
        p_end = self.parse_bound_date(clean, is_end=True)
        if p_start is None or p_end is None:
            return True
        if self.start_date is not None and p_end < self.start_date:
            return False
        if self.end_date is not None and p_start > self.end_date:
            return False
        return True
