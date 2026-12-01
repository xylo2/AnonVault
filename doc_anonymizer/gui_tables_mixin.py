# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_tables_mixin.py."""
import math
import re
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
from doc_anonymizer.gui_sms_table_mixin import GuiSmsTableMixin
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


class GuiTablesMixin(GuiSmsTableMixin, GuiChatTableMixin, GuiDuplicateTableMixin):
    """Tableau filtrable, paginé et triable des contacts et carnets."""

    controller: Any
    current_ini_var: tk.StringVar
    status_var: tk.StringVar
    PAGE_SIZE: int = 200

    @staticmethod
    def _matches_search_query(query: str, *fields: str) -> bool:
        """Retourne True si tous les mots de la requête apparaissent dans les champs."""
        if not query:
            return True
        haystack: str = " ".join(f for f in fields if f).lower()
        return all(tok in haystack for tok in query.split())

    def _schedule_debounced_save(
        self, attr_name: str, callback: Any, delay_ms: int = 350
    ) -> None:
        """Planifie une sauvegarde différée pour éviter de bloquer l'interface."""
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
        """Remonte l'ascenseur vertical d'un Treeview tout en haut de la liste."""
        if tree is not None and hasattr(tree, "yview_moveto"):
            try:
                tree.yview_moveto(0.0)
            except tk.TclError:
                pass
    def _paginate_and_update_controls(
        self, filtered: List[Tuple[int, Dict[str, Any]]],
        page_attr: str, info_var_attr: str, prev_btn_attr: str, next_btn_attr: str,
    ) -> List[Tuple[int, Dict[str, Any]]]:
        """Découpe la liste filtrée en pages et met à jour les boutons de pagination."""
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

    def _refresh_contact_filter_list(self) -> None:
        """Charge les contacts détectés et actualise le tableau de l'étape 2."""
        ini_path: str = self.current_ini_var.get()
        if not ini_path:
            return
        self.contact_page_index: int = 0
        self.contact_filter_items = self.controller.load_contact_filter_items(ini_path)
        self._render_contact_filter_tree(reset_scroll=True)

    def _persist_contact_filter_now(self) -> None:
        """Sauvegarde immédiatement les décisions de filtrage des contacts."""
        ini_path: str = self.current_ini_var.get()
        if ini_path and hasattr(self, "contact_filter_items"):
            kept: int = self.controller.save_contact_filter_selection(
                ini_path, self.contact_filter_items
            )
            self.status_var.set(
                f"Sélection enregistrée : {kept} contact(s) conservé(s) (incluant « À trier »)."
            )

    def _get_contact_min_messages(self) -> int:
        """Extrait le seuil minimal de messages sélectionné pour les contacts."""
        raw: str = (
            self.contact_min_msg_var.get()  # type: ignore[attr-defined]
            if hasattr(self, "contact_min_msg_var")
            else ""
        )
        m = re.search(r"(\d+)", raw)
        return int(m.group(1)) if m else 0

    def _on_contact_view_changed(self) -> None:
        """Réinitialise la pagination, le scroll et rafraîchit la vue des contacts."""
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    def _change_contact_page(self, delta: int) -> None:
        """Change la page courante du tableau des contacts et remonte en haut."""
        self.contact_page_index = max(0, getattr(self, "contact_page_index", 0) + delta)
        self._render_contact_filter_tree(reset_scroll=True)
    def _on_contact_search_typed(self, _event: object = None) -> None:
        """Filtre dynamiquement le tableau des contacts et remonte en haut."""
        if hasattr(self, "ent_contact_search"):
            self.contact_filter_search_var.set(self.ent_contact_search.get())  # type: ignore[attr-defined]
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    def _sort_contacts_by_column(self, col_id: str) -> None:
        """Trie le tableau des contacts selon la colonne cliquée."""
        cur_col: str = getattr(self, "contact_sort_col", "alias")
        cur_rev: bool = getattr(self, "contact_sort_reverse", False)
        self.contact_sort_reverse = (not cur_rev) if cur_col == col_id else (col_id == "count")
        self.contact_sort_col = col_id
        self.contact_page_index = 0
        self._render_contact_filter_tree(reset_scroll=True)

    @staticmethod
    def _contact_decision(item: Dict[str, Any]) -> str:
        """Retourne l'état tri-state d'un contact ('undecided', 'keep', 'ignore')."""
        dec: str = str(item.get("decision") or "")
        if dec in {"undecided", "keep", "ignore"}:
            return dec
        return "keep" if item.get("selected", True) else "ignore"

    def _contact_sort_key(self, item: Dict[str, Any]) -> Tuple[Any, ...]:
        """Calcule la clé de tri d'une ligne de contact."""
        alias_low: str = str(item.get("display_name") or "").lower()
        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
        doms_s: str = ", ".join(TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))).lower()
        cnt: int = int(item.get("count", 0))
        sort_c: str = getattr(self, "contact_sort_col", "alias")
        if sort_c == "keep":
            return ({"undecided": 0, "keep": 1, "ignore": 2}[self._contact_decision(item)], alias_low)
        if sort_c == "domain":
            return (doms_s == "", doms_s, alias_low)
        if sort_c == "phones":
            return (phones_s == "", phones_s, alias_low)
        if sort_c == "emails":
            return (emails_s == "", emails_s.lower(), alias_low)
        if sort_c == "count":
            return (cnt, alias_low)
        return (alias_low, doms_s, emails_s.lower(), phones_s)

    def _sync_contact_domain_dropdown(self, items_list: Optional[List[Dict[str, Any]]] = None) -> None:
        """Met à jour le menu déroulant des domaines e-mail avec compteurs."""
        combo = getattr(self, "combo_contact_domain", None)
        var = getattr(self, "contact_domain_var", None)
        if combo is None or var is None:
            return
        source_items = items_list if items_list is not None else getattr(self, "contact_filter_items", [])
        counts: Dict[str, int] = {}
        for it in source_items:
            for dom in TreeviewTableHelper.extract_contact_domains(it.get("identifiers", [])):
                counts[dom] = counts.get(dom, 0) + 1
        sorted_doms = sorted(counts.items(), key=lambda pair: (-next(reversed(pair)), next(iter(pair))))
        options: List[str] = ["Tous domaines"] + [f"{dom} ({cnt})" for dom, cnt in sorted_doms]
        combo.configure(values=options)
        cur_sel: str = var.get()
        if cur_sel not in options:
            base_dom: str = next(iter(cur_sel.split(" (", 1)), "")
            matched = next((opt for opt in options if opt.startswith(f"{base_dom} (")), None)
            var.set(matched if matched else "Tous domaines")

    def _selected_domain_filter(self) -> str:
        """Retourne le nom de domaine actif (sans compteur) ou vide si 'Tous domaines'."""
        raw: str = self.contact_domain_var.get() if hasattr(self, "contact_domain_var") else ""  # type: ignore[attr-defined]
        if not raw or raw == "Tous domaines":
            return ""
        return next(iter(raw.split(" (", 1)), "").strip().lower()
    def _iter_filtered_contacts(self) -> List[Tuple[int, Dict[str, Any]]]:
        """Retourne les (index_origine, item) correspondant aux filtres et au tri actifs."""
        from doc_anonymizer.contact_grouping_service import ContactGroupingService

        query: str = self.contact_filter_search_var.get().strip().lower() if hasattr(self, "contact_filter_search_var") else ""  # type: ignore[attr-defined]
        view_mode: str = self.contact_filter_view_var.get() if hasattr(self, "contact_filter_view_var") else "Tous"  # type: ignore[attr-defined]
        dom_filter: str = self._selected_domain_filter()
        min_msgs: int = self._get_contact_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        indexed = sorted(enumerate(items_list), key=lambda pair: self._contact_sort_key(next(reversed(pair))), reverse=getattr(self, "contact_sort_reverse", False))
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            dec: str = self._contact_decision(item)
            if (view_mode == "À trier" and dec != "undecided") or (view_mode == "Gardés" and dec != "keep") or (view_mode == "Mis de côté" and dec != "ignore"):
                continue
            if view_mode == "Fusionnés" and not ContactGroupingService.is_grouped_contact(item):
                continue
            if int(item.get("count", 0)) < min_msgs:
                continue
            doms = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
            if dom_filter and dom_filter not in doms:
                continue
            phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            if self._matches_search_query(query, str(item.get("display_name") or ""), ", ".join(doms), phones_s, emails_s):
                filtered.append((orig_idx, item))
        return filtered

    def _render_contact_filter_tree(self, reset_scroll: bool = False) -> None:
        """Affiche la page courante des contacts tri-state dans le Treeview."""
        from doc_anonymizer.contact_grouping_service import ContactGroupingService

        if not hasattr(self, "contacts_filter_tree"):
            return
        tree = self.contacts_filter_tree  # type: ignore[attr-defined]
        for iid in tree.get_children():
            tree.delete(iid)
        tree.tag_configure("undecided", background="#f8fafc", foreground="#334155")
        tree.tag_configure("kept", background="#ecfdf5", foreground="#065f46")
        tree.tag_configure("ignored", background="#fef2f2", foreground="#991b1b")
        cols_lbl = {"keep": "STATUT", "alias": "CONTACT", "domain": "DOMAINE", "phones": "TÉLÉPHONE", "emails": "EMAIL", "count": "MESSAGES"}
        cur_c, cur_r = getattr(self, "contact_sort_col", "alias"), getattr(self, "contact_sort_reverse", False)
        for col_id, base_lbl in cols_lbl.items():
            arrow: str = (" ▼" if cur_r else " ▲") if cur_c == col_id else ""
            tree.heading(col_id, text=f"{base_lbl}{arrow}", command=lambda c=col_id: self._sort_contacts_by_column(c))
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        self._sync_contact_domain_dropdown(items_list)
        undecided_tot = sum(1 for it in items_list if self._contact_decision(it) == "undecided")
        kept_tot = sum(1 for it in items_list if self._contact_decision(it) == "keep")
        ignored_tot = sum(1 for it in items_list if self._contact_decision(it) == "ignore")
        grouped_tot = sum(1 for it in items_list if ContactGroupingService.is_grouped_contact(it))
        state_meta = {"undecided": ("? À trier", "undecided"), "keep": ("✓ Garder", "kept"), "ignore": ("✕ Mis de côté", "ignored")}
        for orig_idx, item in self._paginate_and_update_controls(self._iter_filtered_contacts(), "contact_page_index", "contact_page_info_var", "btn_contact_prev_page", "btn_contact_next_page"):
            lbl_st, tag_st = state_meta[self._contact_decision(item)]
            doms_s = ", ".join(TreeviewTableHelper.extract_contact_domains(item.get("identifiers", [])))
            phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(item.get("identifiers", []))
            cnt_val = int(item.get("count", 0))
            raw_disp = str(item.get("display_name") or "")
            disp_lbl = f"⇄ {raw_disp}" if ContactGroupingService.is_grouped_contact(item) else raw_disp
            tree.insert("", "end", iid=str(orig_idx), values=(lbl_st, disp_lbl, doms_s, phones_s, emails_s, f"{cnt_val} msg" if cnt_val > 0 else "—"), tags=(tag_st,))
        if reset_scroll:
            self._scroll_tree_to_top(tree)
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set(f"{undecided_tot} à trier • {kept_tot} gardé(s) • {ignored_tot} mis de côté • {grouped_tot} fusionné(s) — {undecided_tot + kept_tot} conservé(s) sur {len(items_list)}.")  # type: ignore[attr-defined]
        if hasattr(self, "tabs_contact_view"):
            self.tabs_contact_view.set_option_labels({"Tous": f"Tous ({len(items_list)})", "À trier": f"À trier ({undecided_tot})", "Gardés": f"Gardés ({kept_tot})", "Mis de côté": f"Mis de côté ({ignored_tot})", "Fusionnés": f"Fusionnés ({grouped_tot})"})  # type: ignore[attr-defined]
    def _toggle_contact_row_by_id(self, row_id: str) -> None:
        """Fait cycler l'état d'un contact : À trier -> Garder -> Mis de côté."""
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        if row_id and row_id.isdigit() and 0 <= int(row_id) < len(items_list):
            idx: int = int(row_id)
            cycle = {"undecided": "keep", "keep": "ignore", "ignore": "undecided"}
            nxt: str = cycle[self._contact_decision(items_list[idx])]
            items_list[idx]["decision"] = nxt
            items_list[idx]["selected"] = nxt != "ignore"
            self._render_contact_filter_tree()
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_contact_save_after_id", self._persist_contact_filter_now)

    def _toggle_selected_contact_filter(self, _event: object = None) -> None:
        """Fait cycler l'état des contacts sélectionnés via la barre d'espace."""
        sel = self.contacts_filter_tree.selection()  # type: ignore[attr-defined]
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        cycle = {"undecided": "keep", "keep": "ignore", "ignore": "undecided"}
        changed: bool = False
        for iid in sel:
            if str(iid).isdigit() and 0 <= int(iid) < len(items_list):
                idx: int = int(iid)
                nxt: str = cycle[self._contact_decision(items_list[idx])]
                items_list[idx]["decision"] = nxt
                items_list[idx]["selected"] = nxt != "ignore"
                changed = True
        if changed:
            self._render_contact_filter_tree()
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
            self._schedule_debounced_save("_contact_save_after_id", self._persist_contact_filter_now)

    def _select_all_visible_contacts(self, _event: object = None) -> str:
        """Sélectionne toutes les lignes affichées sur la page courante (Ctrl+A)."""
        if hasattr(self, "contacts_filter_tree"):
            children = self.contacts_filter_tree.get_children()  # type: ignore[attr-defined]
            if children:
                self.contacts_filter_tree.selection_set(children)  # type: ignore[attr-defined]
        return "break"

    def _set_all_contacts_selected(self, selected: bool, exclusive: bool = False) -> None:
        """Garde ou met de côté en masse les contacts correspondant aux filtres actifs."""
        matched_set = {orig_idx for orig_idx, _ in self._iter_filtered_contacts()}
        for idx, item in enumerate(getattr(self, "contact_filter_items", [])):
            if idx in matched_set:
                item["decision"] = "keep" if selected else "ignore"
                item["selected"] = selected
            elif exclusive and selected:
                item["decision"] = "ignore"
                item["selected"] = False
        self._render_contact_filter_tree()
        if hasattr(self, "contacts_filter_tree"):
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_contact_filter_now()

    def _apply_contact_decision_batch(self, decision: str) -> None:
        """Applique une décision aux lignes sélectionnées (ou à tout le filtre)."""
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = self.contacts_filter_tree.selection() if hasattr(self, "contacts_filter_tree") else ()  # type: ignore[attr-defined]
        target_indices: List[int] = [int(iid) for iid in sel if str(iid).isdigit() and 0 <= int(iid) < len(items_list)] if sel else [orig_idx for orig_idx, _ in self._iter_filtered_contacts()]
        for idx in target_indices:
            items_list[idx]["decision"] = decision
            items_list[idx]["selected"] = decision != "ignore"
        self._render_contact_filter_tree()
        if hasattr(self, "contacts_filter_tree"):
            self.contacts_filter_tree.selection_remove(self.contacts_filter_tree.selection())  # type: ignore[attr-defined]
        self._persist_contact_filter_now()

    def _merge_selected_contacts_ui(self) -> None:
        """Fusionne les contacts sélectionnés sous un même nom unifié."""
        from tkinter import messagebox, simpledialog

        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = self.contacts_filter_tree.selection() if hasattr(self, "contacts_filter_tree") else ()  # type: ignore[attr-defined]
        chosen = [items_list[int(i)] for i in sel if str(i).isdigit() and 0 <= int(i) < len(items_list)]
        if len(chosen) < 2:
            messagebox.showinfo("Sélection multiple requise", "Sélectionnez au moins 2 contacts à fusionner.")
            return
        default_name: str = str(next(iter(chosen)).get("display_name") or "").strip()
        new_name = simpledialog.askstring("Fusionner les contacts", "Nom unifié du contact fusionné :", initialvalue=default_name, parent=self)  # type: ignore[arg-type]
        if not new_name or not new_name.strip():
            return
        merged_lbl = self.controller.merge_contact_items(ini_path, chosen, new_name.strip(), items_list)
        if merged_lbl:
            self._refresh_contact_filter_list()
            self.status_var.set(f"{len(chosen)} contact(s) fusionné(s) sous « {merged_lbl} ».")

    def _split_selected_contact_ui(self) -> None:
        """Défusionne le contact sélectionné en fiches distinctes par coordonnée."""
        from tkinter import messagebox

        ini_path: str = self.current_ini_var.get()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        sel = self.contacts_filter_tree.selection() if hasattr(self, "contacts_filter_tree") else ()  # type: ignore[attr-defined]
        chosen = [items_list[int(i)] for i in sel if str(i).isdigit() and 0 <= int(i) < len(items_list)]
        if not chosen:
            messagebox.showinfo("Sélection requise", "Sélectionnez un contact fusionné à défusionner.")
            return
        total_split: int = sum(self.controller.split_contact_item(ini_path, it, items_list) for it in chosen)
        if total_split == 0:
            messagebox.showinfo("Défusion impossible", "Ce contact ne contient qu'une seule coordonnée.")
            return
        self._refresh_contact_filter_list()
        self.status_var.set(f"Contact défusionné en {total_split} fiche(s) distincte(s).")

    def _save_contact_filter_and_continue(self) -> None:
        """Enregistre la sélection contacts et passe à l'étape 2 bis (export facultatif)."""
        self._persist_contact_filter_now()
        self._show_page("contacts_export")  # type: ignore[attr-defined]
