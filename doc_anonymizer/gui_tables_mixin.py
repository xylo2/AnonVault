# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Tableau filtrable, paginé et triable des contacts et carnets."""

import math
import re
import sys
import threading
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_contact_actions_mixin import GuiContactActionsMixin
from doc_anonymizer.gui_contact_table_helpers import (
    build_contact_sort_key,
    build_domain_dropdown_options,
    contact_decision,
    filter_and_sort_contacts,
)
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_loading_banner import set_loading_banner_state
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


class GuiTablesMixin(
    GuiContactActionsMixin,
    GuiSmsTableMixin,
    GuiChatTableMixin,
    GuiDuplicateTableMixin,
):
    """Tableau filtrable, paginé et triable des contacts et carnets."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    PAGE_SIZE: int = 200

    @staticmethod
    def _matches_search_query(query: str, *fields: str) -> bool:
        """Retourne True si tous les mots de la requête apparaissent."""
        if not query:
            return True
        haystack: str = " ".join(f for f in fields if f).lower()
        return all(tok in haystack for tok in query.split())

    def _schedule_debounced_save(
        self, attr_name: str, callback: Any, delay_ms: int = 350
    ) -> None:
        """Planifie une sauvegarde différée non bloquante."""
        prev_id = getattr(self, attr_name, None)
        if prev_id is not None and hasattr(self, "after_cancel"):
            try:
                self.after_cancel(prev_id)  # type: ignore[attr-defined]
            except (tk.TclError, ValueError):
                pass
        if hasattr(self, "after"):
            setattr(self, attr_name, self.after(delay_ms, callback))  # type: ignore[attr-defined]
        else:
            callback()

    @staticmethod
    def _scroll_tree_to_top(tree: Any) -> None:
        """Remonte l'ascenseur vertical d'un Treeview tout en haut."""
        if tree is not None and hasattr(tree, "yview_moveto"):
            try:
                tree.yview_moveto(0.0)
            except tk.TclError:
                pass

    def _paginate_and_update_controls(
        self,
        filtered: List[Tuple[int, Dict[str, Any]]],
        page_attr: str,
        info_var_attr: str,
        prev_btn_attr: str,
        next_btn_attr: str,
    ) -> List[Tuple[int, Dict[str, Any]]]:
        """Découpe la liste filtrée en pages et met à jour la pagination."""
        total_items: int = len(filtered)
        total_pages: int = max(1, math.ceil(total_items / self.PAGE_SIZE))
        cur_page: int = min(max(0, getattr(self, page_attr, 0)), total_pages - 1)
        setattr(self, page_attr, cur_page)
        start: int = cur_page * self.PAGE_SIZE
        if hasattr(self, info_var_attr):
            getattr(self, info_var_attr).set(
                f"Page {cur_page + 1} / {total_pages} ({total_items} élément(s))"
            )
        prev_state: str = "normal" if cur_page > 0 else "disabled"
        next_state: str = "normal" if (cur_page + 1) < total_pages else "disabled"
        if hasattr(self, prev_btn_attr):
            getattr(self, prev_btn_attr).configure(state=prev_state)
        if hasattr(self, next_btn_attr):
            getattr(self, next_btn_attr).configure(state=next_state)
        return filtered[start : start + self.PAGE_SIZE]

    def _toggle_contacts_loading_banner(
        self, active: bool, message: str = "", cur: int = 0, tot: int = 0
    ) -> None:
        """Affiche ou masque le bandeau animé de chargement de l'étape 2."""
        if not hasattr(self, "contacts_loading_box"):
            return
        prog = (cur, tot) if tot > 0 else None
        set_loading_banner_state(
            self.contacts_loading_box,  # type: ignore[attr-defined]
            self.contacts_loading_text_var,  # type: ignore[attr-defined]
            self.contacts_loading_pbar,  # type: ignore[attr-defined]
            active,
            message=message,
            before_widget=getattr(self, "contacts_filter_bars_anchor", None),
            progress=prog,
        )

    def _apply_loaded_contact_data(
        self, ini_path: str, items: List[Dict[str, Any]]
    ) -> None:
        """Applique les contacts chargés si le dossier est toujours actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self._toggle_contacts_loading_banner(False)
        self.contact_page_index: int = 0
        self.contact_filter_items = items
        self._render_contact_filter_tree(reset_scroll=True)

    def _refresh_contact_filter_list(self) -> None:
        """Charge les contacts en arrière-plan et actualise l'étape 2."""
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
        if getattr(self, "_contacts_loading_ini", "") == ini_path:
            return
        self._contacts_loading_ini = ini_path
        msg_load: str = "Analyse des carnets, SMS et courriels en cours..."
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set(msg_load)  # type: ignore[attr-defined]
        self._toggle_contacts_loading_banner(True, msg_load)
        if hasattr(self, "_set_background_task"):
            self._set_background_task("contacts_load", msg_load)  # type: ignore[attr-defined]
        self._start_contact_bg_loader(ini_path)

    def _start_contact_bg_loader(self, ini_path: str) -> None:
        """Démarre le thread secondaire de chargement des contacts."""

        def _on_prog(msg: str, cur: int = 0, tot: int = 0) -> None:
            """Relaye l'avancement en direct sur le thread Tkinter."""
            if getattr(self, "_closing", False) or not hasattr(self, "after"):
                return
            try:
                self.after(
                    0,
                    lambda m=msg, c=cur, t=tot: self._toggle_contacts_loading_banner(
                        True, m, c, t
                    ),
                )  # type: ignore[attr-defined]
            except (RuntimeError, tk.TclError):
                pass

        def _bg() -> None:
            """Charge les contacts hors du thread principal."""
            EmailArchiveIndexCache.set_progress_callback(_on_prog)
            try:
                loaded = self.controller.load_contact_filter_items(ini_path)
            except Exception:
                loaded = []
            finally:
                EmailArchiveIndexCache.set_progress_callback(None)

            def _ui() -> None:
                """Finalise le chargement sur le thread Tkinter."""
                self._contacts_loading_ini = ""
                self._toggle_contacts_loading_banner(False)
                if hasattr(self, "_set_background_task"):
                    self._set_background_task("contacts_load", "")  # type: ignore[attr-defined]
                self._apply_loaded_contact_data(ini_path, loaded)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()

    def _persist_contact_filter_now(self) -> None:
        """Sauvegarde immédiatement les décisions de filtrage."""
        ini_path: str = self.current_ini_var.get()
        if ini_path and hasattr(self, "contact_filter_items"):
            kept: int = self.controller.save_contact_filter_selection(
                ini_path, self.contact_filter_items
            )
            self.status_var.set(
                f"Sélection enregistrée : {kept} contact(s) conservé(s)."
            )

    def _get_contact_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné."""
        raw: str = (
            self.contact_min_msg_var.get()
            if hasattr(self, "contact_min_msg_var")
            else ""
        )  # type: ignore[attr-defined]
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_contact_view_changed(self) -> None:
        """Réinitialise la pagination, le scroll et rafraîchit la vue."""
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    def _change_contact_page(self, delta: int) -> None:
        """Change la page courante du tableau des contacts."""
        self.contact_page_index = max(0, getattr(self, "contact_page_index", 0) + delta)
        self._render_contact_filter_tree(reset_scroll=True)

    def _on_contact_search_typed(self, _event: object = None) -> None:
        """Filtre dynamiquement le tableau des contacts."""
        if hasattr(self, "ent_contact_search"):
            self.contact_filter_search_var.set(self.ent_contact_search.get())  # type: ignore[attr-defined]
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    def _sort_contacts_by_column(self, col_id: str) -> None:
        """Trie le tableau des contacts selon la colonne cliquée."""
        cur_col: str = getattr(self, "contact_sort_col", "alias")
        cur_rev: bool = getattr(self, "contact_sort_reverse", False)
        self.contact_sort_reverse = (
            (not cur_rev) if cur_col == col_id else (col_id == "count")
        )
        self.contact_sort_col = col_id
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    @staticmethod
    def _contact_decision(item: Dict[str, Any]) -> str:
        """Retourne l'état tri-state d'un contact."""
        return contact_decision(item)

    def _contact_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne de contact."""
        return build_contact_sort_key(item, getattr(self, "contact_sort_col", "alias"))

    def _sync_contact_domain_dropdown(
        self, items_list: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Met à jour le menu déroulant des domaines e-mail."""
        combo, var = (
            getattr(self, "combo_contact_domain", None),
            getattr(self, "contact_domain_var", None),
        )
        if combo is None or var is None:
            return
        options = build_domain_dropdown_options(
            items_list
            if items_list is not None
            else getattr(self, "contact_filter_items", [])
        )
        combo.configure(values=options)
        cur_sel: str = var.get()
        if cur_sel not in options:
            base_dom: str = next(iter(cur_sel.split(" (", 1)), "")
            matched = next(
                (opt for opt in options if opt.startswith(f"{base_dom} (")), None
            )
            var.set(matched if matched else "Tous domaines")

    def _selected_domain_filter(self) -> str:
        """Retourne le domaine actif sans compteur ou '__NONE__'."""
        raw: str = (
            self.contact_domain_var.get() if hasattr(self, "contact_domain_var") else ""
        )  # type: ignore[attr-defined]
        if not raw or raw == "Tous domaines":
            return ""
        base: str = next(iter(raw.split(" (", 1)), "").strip().lower()
        return "__NONE__" if base == "sans domaine" else base

    def _iter_filtered_contacts(self) -> List[Tuple[int, Dict[str, Any]]]:
        """Retourne les contacts correspondant aux filtres cumulatifs."""
        filters = {
            "sort_col": getattr(self, "contact_sort_col", "alias"),
            "sort_rev": getattr(self, "contact_sort_reverse", False),
            "query": self.contact_filter_search_var.get().strip().lower()
            if hasattr(self, "contact_filter_search_var")
            else "",  # type: ignore[attr-defined]
            "view_mode": self.contact_filter_view_var.get()
            if hasattr(self, "contact_filter_view_var")
            else "Tous",  # type: ignore[attr-defined]
            "group_mode": self.contact_group_var.get()
            if hasattr(self, "contact_group_var")
            else "Tous types",  # type: ignore[attr-defined]
            "dom_filter": self._selected_domain_filter(),
            "min_msgs": self._get_contact_min_messages(),
        }
        return filter_and_sort_contacts(
            getattr(self, "contact_filter_items", []),
            filters,
            self._matches_search_query,
        )

    def _render_contact_filter_tree(self, reset_scroll: bool = False) -> None:
        """Affiche la page courante des contacts dans le Treeview."""
        if not hasattr(self, "contacts_filter_tree"):
            return
        tree = self.contacts_filter_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("undecided", background="#f8fafc", foreground="#334155")
        tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
        cols_lbl = {
            "keep": "STATUT",
            "alias": "CONTACT",
            "source": "SOURCE",
            "domain": "DOMAINE",
            "phones": "TÉLÉPHONE",
            "emails": "EMAIL",
            "count": "MESSAGES",
        }
        cur_c, cur_r = (
            getattr(self, "contact_sort_col", "alias"),
            getattr(self, "contact_sort_reverse", False),
        )
        for col_id, base_lbl in cols_lbl.items():
            arrow: str = (" ▼" if cur_r else " ▲") if cur_c == col_id else ""
            tree.heading(
                col_id,
                text=f"{base_lbl}{arrow}",
                command=lambda c=col_id: self._sort_contacts_by_column(c),
            )
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        self._sync_contact_domain_dropdown(items_list)
        u_tot = sum(1 for it in items_list if contact_decision(it) == "undecided")
        k_tot = sum(1 for it in items_list if contact_decision(it) == "keep")
        i_tot = sum(1 for it in items_list if contact_decision(it) == "ignore")
        g_tot = sum(
            1 for it in items_list if ContactGroupingService.is_grouped_contact(it)
        )
        d_tot = sum(1 for it in items_list if it.get("is_discovered"))
        meta = {
            "undecided": ("? À trier", "undecided"),
            "keep": ("✓ Garder", "kept"),
            "ignore": ("✕ Mis de côté", "ignored"),
        }
        for orig_idx, item in self._paginate_and_update_controls(
            self._iter_filtered_contacts(),
            "contact_page_index",
            "contact_page_info_var",
            "btn_contact_prev_page",
            "btn_contact_next_page",
        ):
            lbl_st, tag_st = meta[contact_decision(item)]
            doms_s = ", ".join(
                TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
            )
            phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
                item.get("identifiers", [])
            )
            cnt_val = int(item.get("count", 0))
            raw_disp = str(item.get("display_name") or "")
            disp_lbl = (
                f"⇄ {raw_disp}"
                if ContactGroupingService.is_grouped_contact(item)
                else raw_disp
            )
            tree.insert(
                "",
                "end",
                iid=str(orig_idx),
                values=(
                    lbl_st,
                    disp_lbl,
                    str(item.get("source_origin") or "Carnet"),
                    doms_s,
                    phones_s,
                    emails_s,
                    f"{cnt_val} msg" if cnt_val > 0 else "—",
                ),
                tags=(tag_st,),
            )
        if reset_scroll:
            self._scroll_tree_to_top(tree)
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set(
                f"{u_tot} à trier • {k_tot} gardé(s) • {i_tot} mis de côté • "
                f"{d_tot} découvert(s) — {u_tot + k_tot} conservé(s) sur"
                f" {len(items_list)}."
            )  # type: ignore[attr-defined]
        if hasattr(self, "tabs_contact_view"):
            self.tabs_contact_view.set_option_labels(
                {
                    "Tous": f"Tous ({len(items_list)})",
                    "À trier": f"À trier ({u_tot})",
                    "Gardés": f"Gardés ({k_tot})",
                    "Mis de côté": f"Mis de côté ({i_tot})",
                    "Fusionnés": f"Fusionnés ({g_tot})",
                    "Découverts": f"Découverts ({d_tot})",
                }
            )  # type: ignore[attr-defined]
