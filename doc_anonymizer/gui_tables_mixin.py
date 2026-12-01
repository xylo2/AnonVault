# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_tables_mixin.py."""
import re
import sys
import threading
import tkinter as tk
from typing import Any, Callable, Dict, List, Optional, Tuple
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


class GuiTablesMixin(GuiSmsTableMixin, GuiChatTableMixin, GuiDuplicateTableMixin):
    """Gestion des tableaux Contacts, SMS, Messageries et Doublons."""

    PAGE_SIZE: int = 250

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    contact_filter_items: List[Dict[str, Any]]
    contact_sort_col: str
    contact_sort_reverse: bool
    contact_page_index: int
    _contact_save_after_id: Optional[str]

    @staticmethod
    def _matches_search_query(query: str, *fields: str) -> bool:
        """Retourne True si la requête apparaît en sous-chaîne ou par tokens normalisés."""
        if not query:
            return True
        norm_q: str = query.strip().lower()
        compact_q: str = norm_q.replace(" ", "").replace("-", "").replace(".", "")
        for f in fields:
            val: str = str(f or "").lower()
            if norm_q in val:
                return True
            if len(compact_q) >= 3 and compact_q in val.replace(" ", "").replace("-", "").replace(".", ""):
                return True
        tokens: List[str] = [t for t in norm_q.split() if t]
        if len(tokens) > 1:
            joined: str = " ".join(str(f or "").lower() for f in fields)
            return all(tok in joined for tok in tokens)
        return False

    def _schedule_debounced_save(self, attr_name: str, save_fn: Callable[[], None], delay_ms: int = 350) -> None:
        """Planifie une sauvegarde différée sur disque après un délai d'inactivité."""
        old_id = getattr(self, attr_name, None)
        if old_id:
            try:
                self.after_cancel(old_id)  # type: ignore[attr-defined]
            except Exception:
                pass
        new_id = self.after(delay_ms, save_fn)  # type: ignore[attr-defined]
        setattr(self, attr_name, new_id)
    def _paginate_and_update_controls(self, rows: List[Any], page_attr: str, info_var_attr: str, prev_btn_attr: str, next_btn_attr: str) -> List[Any]:
        """Découpe la page courante et met à jour les boutons de pagination."""
        total: int = len(rows)
        total_pages: int = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        cur_page: int = min(max(0, int(getattr(self, page_attr, 0))), total_pages - 1)
        setattr(self, page_attr, cur_page)
        if hasattr(self, info_var_attr):
            getattr(self, info_var_attr).set(f"Page {cur_page + 1} / {total_pages} ({total} élément(s))")
        if hasattr(self, prev_btn_attr):
            getattr(self, prev_btn_attr).configure(state="normal" if cur_page > 0 else "disabled")
        if hasattr(self, next_btn_attr):
            getattr(self, next_btn_attr).configure(state="normal" if cur_page < total_pages - 1 else "disabled")
        return rows[cur_page * self.PAGE_SIZE : (cur_page + 1) * self.PAGE_SIZE]

    def _change_contact_page(self, delta: int) -> None:
        """Change la page courante de la liste des contacts."""
        self.contact_page_index = max(0, self.contact_page_index + delta)
        self._render_contact_filter_tree()

    def _persist_contact_filter_now(self) -> None:
        """Persiste immédiatement la sélection des contacts dans le fichier INI."""
        self._contact_save_after_id = None
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        self.controller.save_contact_filter_selection(ini_path, self.contact_filter_items)
        kept: int = sum(1 for item in self.contact_filter_items if item.get("selected"))
        self.status_var.set(f"Sélection enregistrée : {kept} contact(s) conservé(s).")

    def _apply_loaded_contact_data(self, ini_path: str, items: List[Dict[str, Any]]) -> None:
        """Applique les contacts chargés dans l'interface si le dossier est actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self.contact_filter_items = items
        self.contact_page_index = 0
        self._render_contact_filter_tree()

    def _refresh_contact_filter_list(self) -> None:
        """Charge les contacts en arrière-plan avec barre de statut globale."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        is_sync: bool = (getattr(self, "_sync_docs_tasks", False) or "unittest" in sys.modules) and not getattr(self, "_force_async_bg", False)
        if is_sync:
            self._apply_loaded_contact_data(ini_path, self.controller.load_contact_filter_items(ini_path))
            return
        if getattr(self, "_contacts_loading_ini", "") == ini_path:
            return
        self._contacts_loading_ini = ini_path
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set("Analyse des carnets et contacts en cours...")  # type: ignore[attr-defined]
        if hasattr(self, "_set_background_task"):
            self._set_background_task("contacts_load", "Analyse des carnets et contacts...")  # type: ignore[attr-defined]

        def _bg() -> None:
            """Charge les contacts hors du thread principal."""
            try:
                loaded_items = self.controller.load_contact_filter_items(ini_path)
            except Exception:
                loaded_items = []

            def _ui() -> None:
                """Finalise le chargement des contacts sur le thread Tkinter."""
                self._contacts_loading_ini = ""
                if hasattr(self, "_set_background_task"):
                    self._set_background_task("contacts_load", "")  # type: ignore[attr-defined]
                self._apply_loaded_contact_data(ini_path, loaded_items)

            if not getattr(self, "_closing", False) and hasattr(self, "after"):
                try:
                    self.after(0, _ui)  # type: ignore[attr-defined]
                except (RuntimeError, tk.TclError):
                    pass

        threading.Thread(target=_bg, daemon=True).start()
    def _on_contact_view_changed(self, _value: str = "") -> None:
        """Réinitialise la pagination lors d'un changement d'onglet de vue."""
        self.contact_page_index = 0
        self._render_contact_filter_tree()

    def _on_contact_search_typed(self, _event: object = None) -> None:
        """Réinitialise la pagination lors de la saisie dans le champ de recherche."""
        if hasattr(self, "ent_contact_search"):
            self.contact_filter_search_var.set(self.ent_contact_search.get())  # type: ignore[attr-defined]
        self.contact_page_index = 0
        self._render_contact_filter_tree()

    def _sort_contacts_by_column(self, col_id: str) -> None:
        """Trie les contacts selon la colonne sélectionnée."""
        self.contact_sort_reverse = (not self.contact_sort_reverse) if self.contact_sort_col == col_id else (col_id == "count")
        self.contact_sort_col = col_id
        self.contact_page_index = 0
        self._render_contact_filter_tree()

    def _contact_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'un contact selon la colonne courante."""
        name_str: str = str(item.get("display_name") or item.get("alias") or "").lower()
        phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
        if self.contact_sort_col == "keep":
            return (0 if item.get("selected") else 1, -int(item.get("count", 0)), name_str)
        if self.contact_sort_col == "phones":
            return (phones_str == "", phones_str.lower(), name_str)
        if self.contact_sort_col == "emails":
            return (emails_str == "", emails_str.lower(), name_str)
        if self.contact_sort_col == "count":
            return (int(item.get("count", 0)), name_str)
        return (name_str, -int(item.get("count", 0)))

    def _get_contact_min_messages(self) -> int:
        """Retourne le seuil minimal de messages pour le filtre des contacts."""
        raw: str = str(self.contact_min_msg_var.get()) if hasattr(self, "contact_min_msg_var") else ""  # type: ignore[attr-defined]
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0
    def _render_contact_filter_tree(self) -> None:
        """Affiche la page courante des contacts dans le Treeview."""
        for iid in self.contacts_filter_tree.get_children():  # type: ignore[attr-defined]
            self.contacts_filter_tree.delete(iid)  # type: ignore[attr-defined]
        self.contacts_filter_tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")  # type: ignore[attr-defined]
        self.contacts_filter_tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")  # type: ignore[attr-defined]
        for col_id, base_lbl in {"keep": "STATUT", "alias": "CONTACT", "phones": "TÉLÉPHONE", "emails": "EMAIL", "count": "MESSAGES"}.items():
            arrow: str = (" ▼" if self.contact_sort_reverse else " ▲") if self.contact_sort_col == col_id else ""
            self.contacts_filter_tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_contacts_by_column(c))  # type: ignore[attr-defined]
        query: str = self.contact_filter_search_var.get().strip().lower()  # type: ignore[attr-defined]
        view_mode: str = self.contact_filter_view_var.get() if hasattr(self, "contact_filter_view_var") else "Tous"
        min_msgs: int = self._get_contact_min_messages()
        kept_total: int = sum(1 for it in self.contact_filter_items if it.get("selected"))
        ignored_total: int = len(self.contact_filter_items) - kept_total
        indexed = list(enumerate(self.contact_filter_items))
        indexed.sort(key=lambda pair: self._contact_sort_key(next(reversed(pair))), reverse=self.contact_sort_reverse)
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            is_kept: bool = bool(item.get("selected"))
            if (view_mode in ("Gardés uniquement", "Gardés") and not is_kept) or (view_mode in ("Mis de côté uniquement", "Mis de côté") and is_kept) or int(item.get("count", 0)) < min_msgs:
                continue
            name_str: str = str(item.get("display_name") or item.get("alias") or "")
            phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            if self._matches_search_query(query, name_str, phones_str, emails_str):
                filtered.append((orig_idx, item))
        for orig_idx, item in self._paginate_and_update_controls(filtered, "contact_page_index", "contact_page_info_var", "btn_contact_prev_page", "btn_contact_next_page"):
            is_kept = bool(item.get("selected"))
            name_str = str(item.get("display_name") or item.get("alias") or "")
            phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            self.contacts_filter_tree.insert("", "end", iid=str(orig_idx), values=("✓ Garder" if is_kept else "✕ Mis de côté", name_str, phones_str, emails_str, f"{item.get('count', 0)} msg"), tags=("kept" if is_kept else "ignored",))  # type: ignore[attr-defined]
        self.contact_filter_summary_var.set(f"{kept_total} gardé(s) (vert) • {ignored_total} mis de côté (rouge) — Total : {len(self.contact_filter_items)} contact(s).")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_contact_view"):
            self.tabs_contact_view.set_option_labels({"Tous": f"Tous ({len(self.contact_filter_items)})", "Gardés": f"Gardés ({kept_total})", "Mis de côté": f"Mis de côté ({ignored_total})"})  # type: ignore[attr-defined]

    def _toggle_contact_row_by_id(self, row_id: str) -> None:
        """Inverse la sélection d'un contact identifié par son index."""
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(self.contact_filter_items):
            idx: int = int(row_id)
            self.contact_filter_items[idx]["selected"] = not bool(self.contact_filter_items[idx].get("selected"))
            self._render_contact_filter_tree()
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_contact_save_after_id", self._persist_contact_filter_now)

    def _toggle_selected_contact_filter(self, _event: object = None) -> None:
        """Inverse la sélection du contact actif au clavier."""
        sel = self.contacts_filter_tree.selection()  # type: ignore[attr-defined]
        if sel:
            self._toggle_contact_row_by_id(next(iter(sel)))

    def _set_all_contacts_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Applique une sélection en masse aux contacts filtrés."""
        query: str = self.contact_filter_search_var.get().strip().lower()  # type: ignore[attr-defined]
        min_msgs: int = self._get_contact_min_messages() if selected else 0
        for item in self.contact_filter_items:
            name_str: str = str(item.get("display_name") or item.get("alias") or "")
            phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            if int(item.get("count", 0)) >= min_msgs and self._matches_search_query(query, name_str, phones_str, emails_str):
                item["selected"] = selected
            elif exclusive and selected:
                item["selected"] = False
        self._render_contact_filter_tree()
        self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_contact_filter_now()

    def _save_contact_filter_and_continue(self) -> None:
        """Enregistre la sélection des contacts et passe à l'étape SMS."""
        self._persist_contact_filter_now()
        self._show_page("sms")  # type: ignore[attr-defined]
