# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_tables_mixin.py."""
from collections import Counter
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
    DECISION_CYCLE: Dict[str, str] = {
        "undecided": "keep",
        "keep": "ignore",
        "ignore": "undecided",
    }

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
        """Persiste immédiatement les décisions contacts dans le dossier actif."""
        self._contact_save_after_id = None
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        self.controller.save_contact_filter_selection(ini_path, self.contact_filter_items)
        kept: int = sum(1 for item in self.contact_filter_items if item.get("selected"))
        self.status_var.set(f"Sélection enregistrée : {kept} contact(s) conservé(s) (incluant « À trier »).")
    def _apply_loaded_contact_data(self, ini_path: str, items: List[Dict[str, Any]]) -> None:
        """Applique les contacts chargés dans l'interface si le dossier est actif."""
        if getattr(self, "_closing", False) or ini_path != self.current_ini_var.get():
            return
        self.contact_filter_items = items
        self.contact_page_index = 0
        self._sync_contact_domain_dropdown()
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

    def _sync_contact_domain_dropdown(self) -> None:
        """Met à jour la liste des domaines présents dans le menu déroulant."""
        combo = getattr(self, "combo_contact_domain", None)
        var = getattr(self, "contact_domain_var", None)
        if combo is None or var is None:
            return
        dom_counts: Counter[str] = Counter()
        for item in self.contact_filter_items:
            for dom in TreeviewTableHelper.extract_contact_domains(item.get("identifiers", [])):
                dom_counts[dom] += 1
        sorted_doms = sorted(dom_counts.items(), key=lambda pair: (-pair[1], pair[0]))
        options: List[str] = ["Tous domaines"] + [f"{d} ({c})" for d, c in sorted_doms]
        combo.configure(values=options)
        if var.get() not in options:
            var.set("Tous domaines")
    @staticmethod
    def _contact_item_decision(item: Dict[str, Any]) -> str:
        """Retourne l'état normalisé ('undecided', 'keep', 'ignore') d'un contact."""
        dec: str = str(item.get("decision") or "")
        return dec if dec in {"undecided", "keep", "ignore"} else ("keep" if item.get("selected") else "ignore")

    def _get_selected_contact_domain(self) -> str:
        """Extrait le nom de domaine actif depuis contact_domain_var."""
        raw: str = str(self.contact_domain_var.get()) if hasattr(self, "contact_domain_var") else ""  # type: ignore[attr-defined]
        return "" if (not raw or raw == "Tous domaines") else next(iter(raw.split(" (", 1)), "").strip().lower()

    def _on_contact_view_changed(self, _value: str = "") -> None:
        """Réinitialise la pagination lors d'un changement d'onglet ou de domaine."""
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
        """Calcule la clé de tri d'un contact (statut, domaine, nom, volume)."""
        name_str: str = str(item.get("display_name") or item.get("alias") or "").lower()
        phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
        doms: List[str] = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
        dom_str: str = next(iter(doms), "")
        if self.contact_sort_col == "keep":
            rank: int = {"keep": 0, "undecided": 1, "ignore": 2}[self._contact_item_decision(item)]
            return (rank, -int(item.get("count", 0)), name_str)
        if self.contact_sort_col == "domain":
            return (dom_str == "", dom_str, name_str)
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
    def _contact_matches_active_filters(self, item: Dict[str, Any], view_mode: str, dom_filter: str, min_msgs: int, query: str) -> bool:
        """Vérifie si un contact correspond aux filtres (onglet, domaine, volume, recherche)."""
        dec: str = self._contact_item_decision(item)
        if (view_mode == "À trier" and dec != "undecided") or (view_mode in ("Gardés uniquement", "Gardés") and dec != "keep") or (view_mode in ("Mis de côté uniquement", "Mis de côté") and dec != "ignore"):
            return False
        if int(item.get("count", 0)) < min_msgs:
            return False
        doms: List[str] = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
        if dom_filter and dom_filter not in doms:
            return False
        name_str: str = str(item.get("display_name") or item.get("alias") or "")
        phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
        return self._matches_search_query(query, name_str, " ".join(doms), phones_str, emails_str)

    def _render_contact_filter_tree(self) -> None:
        """Affiche la page courante des contacts (3 états, colonne Domaine et compteurs)."""
        tree = self.contacts_filter_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("undecided", background="#f8fafc", foreground="#334155")
        tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
        for col_id, base_lbl in {"keep": "STATUT", "alias": "CONTACT", "domain": "DOMAINE", "phones": "TÉLÉPHONE", "emails": "EMAIL", "count": "MESSAGES"}.items():
            arrow: str = (" ▼" if self.contact_sort_reverse else " ▲") if self.contact_sort_col == col_id else ""
            tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_contacts_by_column(c))
        query: str = self.contact_filter_search_var.get().strip().lower()  # type: ignore[attr-defined]
        view_mode: str = self.contact_filter_view_var.get() if hasattr(self, "contact_filter_view_var") else "Tous"
        dom_filter, min_msgs = self._get_selected_contact_domain(), self._get_contact_min_messages()
        undec_tot = sum(1 for it in self.contact_filter_items if self._contact_item_decision(it) == "undecided")
        kept_tot = sum(1 for it in self.contact_filter_items if self._contact_item_decision(it) == "keep")
        ign_tot = sum(1 for it in self.contact_filter_items if self._contact_item_decision(it) == "ignore")
        indexed = sorted(enumerate(self.contact_filter_items), key=lambda p: self._contact_sort_key(next(reversed(p))), reverse=self.contact_sort_reverse)
        filtered = [(idx, it) for idx, it in indexed if self._contact_matches_active_filters(it, view_mode, dom_filter, min_msgs, query)]
        labels_by_dec = {"undecided": "? À trier", "keep": "✓ Garder", "ignore": "✕ Mis de côté"}
        for orig_idx, item in self._paginate_and_update_controls(filtered, "contact_page_index", "contact_page_info_var", "btn_contact_prev_page", "btn_contact_next_page"):
            dec = self._contact_item_decision(item)
            name_str = str(item.get("display_name") or item.get("alias") or "")
            doms = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
            phones_str, emails_str = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            tree.insert("", "end", iid=str(orig_idx), values=(labels_by_dec[dec], name_str, ", ".join(doms), phones_str, emails_str, f"{item.get('count', 0)} msg"), tags=("kept" if dec == "keep" else dec,))
        self.contact_filter_summary_var.set(f"{undec_tot} à trier • {kept_tot} gardé(s) • {ign_tot} mis de côté — {undec_tot + kept_tot} conservé(s) sur {len(self.contact_filter_items)}.")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_contact_view"):
            self.tabs_contact_view.set_option_labels({"Tous": f"Tous ({len(self.contact_filter_items)})", "À trier": f"À trier ({undec_tot})", "Gardés": f"Gardés ({kept_tot})", "Mis de côté": f"Mis de côté ({ign_tot})"})  # type: ignore[attr-defined]

    def _toggle_contact_row_by_id(self, row_id: str) -> None:
        """Fait cycler l'état d'un contact : À trier -> Garder -> Mis de côté -> À trier."""
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(self.contact_filter_items):
            idx: int = int(row_id)
            next_dec: str = self.DECISION_CYCLE[self._contact_item_decision(self.contact_filter_items[idx])]
            self.contact_filter_items[idx]["decision"], self.contact_filter_items[idx]["selected"] = next_dec, (next_dec != "ignore")
            self._render_contact_filter_tree()
            self._schedule_debounced_save("_contact_save_after_id", self._persist_contact_filter_now)

    def _toggle_selected_contact_filter(self, _event: object = None) -> None:
        """Fait cycler au clavier (Espace) toutes les lignes sélectionnées."""
        sel = self.contacts_filter_tree.selection()  # type: ignore[attr-defined]
        for iid in sel:
            if str(iid).isdigit() and 0 <= int(iid) < len(self.contact_filter_items):
                idx: int = int(iid)
                next_dec = self.DECISION_CYCLE[self._contact_item_decision(self.contact_filter_items[idx])]
                self.contact_filter_items[idx]["decision"], self.contact_filter_items[idx]["selected"] = next_dec, (next_dec != "ignore")
        if sel:
            self._render_contact_filter_tree()
            self._schedule_debounced_save("_contact_save_after_id", self._persist_contact_filter_now)

    def _select_all_visible_contacts(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes affichées sur la page courante (Ctrl+A)."""
        children = self.contacts_filter_tree.get_children()  # type: ignore[attr-defined]
        if children:
            self.contacts_filter_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _apply_contact_decision_batch(self, decision: str) -> None:
        """Applique 'undecided', 'keep' ou 'ignore' aux lignes sélectionnées (ou à tout le filtre)."""
        sel = self.contacts_filter_tree.selection() if hasattr(self, "contacts_filter_tree") else ()  # type: ignore[attr-defined]
        if sel:
            for iid in sel:
                if str(iid).isdigit() and 0 <= int(iid) < len(self.contact_filter_items):
                    self.contact_filter_items[int(iid)]["decision"] = decision
                    self.contact_filter_items[int(iid)]["selected"] = decision != "ignore"
        else:
            query: str = self.contact_filter_search_var.get().strip().lower() if hasattr(self, "contact_filter_search_var") else ""  # type: ignore[attr-defined]
            view_mode: str = self.contact_filter_view_var.get() if hasattr(self, "contact_filter_view_var") else "Tous"
            dom_filter, min_msgs = self._get_selected_contact_domain(), self._get_contact_min_messages()
            for item in self.contact_filter_items:
                if self._contact_matches_active_filters(item, view_mode, dom_filter, min_msgs, query):
                    item["decision"], item["selected"] = decision, (decision != "ignore")
        self._render_contact_filter_tree()
        if hasattr(self, "contacts_filter_tree"):
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_contact_filter_now()

    def _set_all_contacts_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Conserve la compatibilité avec les appels existants en appliquant 'keep' ou 'ignore'."""
        self._apply_contact_decision_batch("keep" if selected else "ignore")

    def _save_contact_filter_and_continue(self) -> None:
        """Enregistre la sélection des contacts et passe à l'étape SMS."""
        self._persist_contact_filter_now()
        self._show_page("sms")  # type: ignore[attr-defined]
