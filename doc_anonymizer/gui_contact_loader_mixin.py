# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Chargement asynchrone et cache rapide des contacts (Étape 2)."""

import tkinter as tk
from typing import Any, Dict, List, Optional
from doc_anonymizer.contact_items_cache import ContactItemsDiskCache
from doc_anonymizer.gui_async_tasks import GuiAsyncTaskOrchestrator
from doc_anonymizer.gui_loading_banner import set_loading_banner_state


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
        me: Any = self
        if not hasattr(self, "contacts_loading_box"):
            return
        set_loading_banner_state(
            me.contacts_loading_box,
            me.contacts_loading_text_var,
            me.contacts_loading_pbar,
            active,
            message=message,
            progress=(cur, tot) if tot > 0 else None,
            worker_slots=worker_slots,
        )

    def _apply_loaded_contact_data(
        self, ini_path: str, items: List[Dict[str, Any]], reset_view: bool = True
    ) -> None:
        """Applique les contacts chargés si le dossier est toujours actif."""
        me: Any = self
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self._toggle_contacts_loading_banner(False)
        self._contacts_loaded_ini: str = ini_path
        if reset_view:
            self.contact_page_index: int = 0
        self.contact_filter_items = items
        me._render_contact_filter_tree(reset_scroll=reset_view)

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
        me: Any = self
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        if not GuiAsyncTaskOrchestrator.is_sync_mode(
            self
        ) and self._try_fast_load_cached_contacts(ini_path):
            return
        msg_load: str = "Analyse des carnets, SMS et courriels en cours..."
        if hasattr(self, "contact_filter_summary_var"):
            me.contact_filter_summary_var.set(msg_load)
        banner = (
            {
                "box": me.contacts_loading_box,
                "text_var": me.contacts_loading_text_var,
                "pbar": me.contacts_loading_pbar,
                "page_key": "setup",
            }
            if hasattr(self, "contacts_loading_box")
            else None
        )
        load_fn = lambda: self.controller.load_contact_filter_items(ini_path)
        apply_fn = lambda res: self._apply_loaded_contact_data(
            ini_path, res if isinstance(res, list) else list()
        )
        GuiAsyncTaskOrchestrator.run_workspace_task(
            self,
            task_key="contacts_load",
            ini_path=ini_path,
            loading_msg=msg_load,
            worker_fn=load_fn,
            apply_fn=apply_fn,
            banner_widgets=banner,
            track_email_progress=True,
        )
