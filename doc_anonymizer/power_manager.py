# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Pont vers desktop_app_kit.power_manager pour le maintien en éveil."""

from doc_anonymizer.sibling_bootstrap import ensure_sibling_path

ensure_sibling_path("DesktopAppKit")

from desktop_app_kit.power_manager import (  # noqa: E402
    SystemSleepInhibitor as _KitSleepInhibitor,
)


class SystemSleepInhibitor(_KitSleepInhibitor):
    """Inhibiteur de mise en veille pré-configuré pour AnonVault."""

    def __init__(self, enabled: bool = True, refresh_interval: float = 30.0) -> None:
        """Initialise l'inhibiteur avec le nom et le motif d'AnonVault."""
        super().__init__(
            enabled=enabled,
            refresh_interval=refresh_interval,
            app_name="doc_anonymizer",
            reason="Transcription et anonymisation en cours",
        )


__all__ = ["SystemSleepInhibitor"]
