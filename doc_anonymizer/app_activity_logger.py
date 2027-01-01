# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Journal d'activité local anonymisé pour le suivi et le diagnostic."""

import datetime
import os
import subprocess
import sys
import threading
import traceback
from typing import Dict, Optional
from doc_anonymizer.log_sanitizer import TechnicalLogSanitizer


class AppActivityLogger:
    """Enregistre des traces horodatées et anonymisées sur disque."""

    _LOCK = threading.Lock()
    _MAX_BYTES: int = 512 * 1024
    _SANITIZERS: Dict[str, TechnicalLogSanitizer] = {}

    @classmethod
    def resolve_log_path(cls, root_dir: str, ini_path: str = "") -> str:
        """Retourne le chemin du fichier journal du dossier ou global."""
        if ini_path and os.path.isfile(ini_path):
            ws_dir: str = os.path.dirname(os.path.abspath(ini_path))
            return os.path.join(ws_dir, "audits", "anonvault_activity.log")
        base_dir: str = os.path.abspath(root_dir)
        return os.path.join(base_dir, "audits", "anonvault_activity.log")

    @classmethod
    def _get_sanitizer(cls, ini_path: str) -> TechnicalLogSanitizer:
        """Retourne un assainisseur de logs mis en cache par dossier."""
        key: str = os.path.abspath(ini_path) if ini_path else ""
        sanitizer = cls._SANITIZERS.get(key)
        if sanitizer is None:
            sanitizer = TechnicalLogSanitizer(ini_path=key)
            cls._SANITIZERS[key] = sanitizer
        return sanitizer

    @classmethod
    def invalidate_sanitizer(cls, ini_path: str = "") -> None:
        """Réinitialise le cache d'assainissement après changement de règles."""
        if not ini_path:
            cls._SANITIZERS.clear()
            return
        cls._SANITIZERS.pop(os.path.abspath(ini_path), None)

    @classmethod
    def _rotate_if_oversized(cls, log_path: str) -> None:
        """Archive le journal précédent s'il dépasse la taille maximale."""
        if not os.path.isfile(log_path):
            return
        try:
            if os.path.getsize(log_path) < cls._MAX_BYTES:
                return
            backup_path: str = log_path + ".prev"
            if os.path.isfile(backup_path):
                os.remove(backup_path)
            os.replace(log_path, backup_path)
        except OSError:
            pass

    @classmethod
    def log_event(
        cls,
        root_dir: str,
        step: str,
        message: str,
        level: str = "INFO",
        ini_path: str = "",
        exc: Optional[BaseException] = None,
    ) -> str:
        """Écrit une entrée horodatée et anonymisée dans le journal local."""
        log_path: str = cls.resolve_log_path(root_dir, ini_path=ini_path)
        ts: str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        raw_line: str = f"[{ts}] [{level.upper()}] [{step}] {message}"
        if exc is not None:
            tb_txt: str = "".join(
                traceback.format_exception(type(exc), exc, exc.__traceback__)
            ).strip()
            raw_line = f"{raw_line}\n{tb_txt}"
        try:
            safe_line: str = cls._get_sanitizer(ini_path).sanitize_line(raw_line)
        except Exception:
            safe_line = raw_line
        with cls._LOCK:
            try:
                os.makedirs(os.path.dirname(log_path), exist_ok=True)
                cls._rotate_if_oversized(log_path)
                with open(log_path, "a", encoding="utf-8") as f_log:
                    f_log.write(safe_line + "\n")
            except OSError:
                pass
        return log_path

    @classmethod
    def open_log_file(cls, root_dir: str, ini_path: str = "") -> str:
        """Crée si besoin puis ouvre le journal dans l'éditeur système."""
        log_path: str = cls.resolve_log_path(root_dir, ini_path=ini_path)
        if not os.path.isfile(log_path):
            cls.log_event(
                root_dir,
                "JOURNAL",
                "Ouverture du journal d'activité local.",
                ini_path=ini_path,
            )
        real_path: str = os.path.realpath(log_path)
        try:
            if sys.platform == "win32":
                os.startfile(real_path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", real_path])
            else:
                subprocess.Popen(["xdg-open", real_path])
        except OSError:
            pass
        return real_path
