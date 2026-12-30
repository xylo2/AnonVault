# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement asynchrone et cache rapide des contacts (Étape 2)."""

import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Optional
from doc_anonymizer.contact_items_cache import ContactItemsDiskCache
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_loading_banner import (
    set_loading_banner_state,
    update_banner_worker_slots,
)
from doc_anonymizer.gui_table_utils import make_throttled_ui_progress


class GuiContactLoaderMixin:
    """Gère le chargement arrière-plan et la restitution des contacts."""

    controller: Any
    current_ini_var: tk.StringVar

    def _toggle_contacts_loading_banner(
        self,
        active: bool,
        message: str = "",
        cur: int = 0,
        tot: int = 0,
        worker_slots: Optional[Dict[int, str]] = None,
    ) -> None:
        """Affiche ou masque le bandeau animé unifié de l'étape 2."""
        if not hasattr(self, "contacts_loading_box"):
            return
        set_loading_banner_state(
            self.contacts_loading_box,  # type: ignore[attr-defined]
            self.contacts_loading_text_var,  # type: ignore[attr-defined]
            self.contacts_loading_pbar,  # type: ignore[attr-defined]
            active,
            message=message,
            before_widget=getattr(self, "contacts_filter_bars_anchor", None),
            progress=(cur, tot) if tot > 0 else None,
            worker_slots=worker_slots,
        )

    def _apply_loaded_contact_data(
        self, ini_path: str, items: List[Dict[str, Any]], reset_view: bool = True
    ) -> None:
        """Applique les contacts chargés si le dossier est toujours actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self._toggle_contacts_loading_banner(False)
        self._contacts_loaded_ini: str = ini_path
        if reset_view:
            self.contact_page_index: int = 0
        self.contact_filter_items = items
        render_fn = self._render_contact_filter_tree  # type: ignore[attr-defined]
        render_fn(reset_scroll=reset_view)

    def _try_fast_load_cached_contacts(self, ini_path: str) -> bool:
        """Restitue instantanément les contacts depuis le cache disque si valide."""
        if not hasattr(self.controller, "resolve_workspace_paths"):
            return False
        try:
            paths = self.controller.resolve_workspace_paths(ini_path)
            imp = self.controller._contact_importer(ini_path)
            imp.sync_active_catalog_sources()
            sig = ContactItemsDiskCache.compute_signature(
                paths, imp.list_contact_files()
            )
            cached = ContactItemsDiskCache.load(paths, sig, imp._load_decisions_map())
            if cached is not None:
                self._apply_loaded_contact_data(ini_path, cached, reset_view=False)
                return True
        except Exception:
            pass
        return False

    def _refresh_contact_filter_list(self) -> None:
        """Charge les contacts (cache instantané ou arrière-plan) à l'étape 2."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        is_sync: bool = (
            getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules
        ) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_loaded_contact_data(
                ini_path, self.controller.load_contact_filter_items(ini_path)
            )
            return
        if self._try_fast_load_cached_contacts(ini_path):
            return
        if getattr(self, "_contacts_loading_ini", "") == ini_path:
            return
        self._contacts_loading_ini = ini_path
        msg_load: str = "Analyse des carnets, SMS et courriels en cours..."
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set(msg_load)  # type: ignore[attr-defined]
        self._toggle_contacts_loading_banner(True, msg_load, 0, 0, worker_slots=dict())
        bg_fn = getattr(self, "_set_background_task", None)
        if callable(bg_fn):
            bg_fn("contacts_load", msg_load)
        self._start_contact_bg_loader(ini_path)

    def _start_contact_bg_loader(self, ini_path: str) -> None:
        """Démarre le thread secondaire de chargement des contacts."""
        on_prog = make_throttled_ui_progress(
            self, lambda m, c, t: self._toggle_contacts_loading_banner(True, m, c, t)
        )

        def _on_slots(slots: Dict[int, str]) -> None:
            """Met à jour les emplacements fixes par thread actif sur l'UI."""
            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(
                        0,
                        lambda s=dict(slots): (
                            update_banner_worker_slots(
                                self.contacts_loading_box,
                                s,  # type: ignore[attr-defined]
                            )
                            if hasattr(self, "contacts_loading_box")
                            else None
                        ),
                    )  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        def _bg() -> None:
            """Charge les contacts hors du thread principal."""
            EmailArchiveIndexCache.set_progress_callback(on_prog, _on_slots)
            try:
                loaded = self.controller.load_contact_filter_items(ini_path)
            except Exception:
                loaded = list()
            finally:
                EmailArchiveIndexCache.set_progress_callback(None, None)

            def _ui() -> None:
                """Finalise le chargement sur le thread Tkinter."""
                self._contacts_loading_ini = ""
                self._toggle_contacts_loading_banner(False)
                bg_fn = getattr(self, "_set_background_task", None)
                if callable(bg_fn):
                    bg_fn("contacts_load", "")
                self._apply_loaded_contact_data(ini_path, loaded)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()
