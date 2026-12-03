# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module gui_tables_mixin.py."""
import math
import re
import tkinter as tk
from typing import Any, Dict, List, Optional, Tuple
from doc_anonymizer.gui_chat_table_mixin import GuiChatTableMixin
from doc_anonymizer.gui_contact_actions_mixin import GuiContactActionsMixin
from doc_anonymizer.gui_duplicate_table_mixin import GuiDuplicateTableMixin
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
        src_low: str = str(item.get("source_origin") or "Carnet").lower()
        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
            item.get("identifiers", [])
        )
        doms_s: str = ", ".join(
            TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
        ).lower()
        cnt: int = int(item.get("count", 0))
        sort_c: str = getattr(self, "contact_sort_col", "alias")
        if sort_c == "keep":
            return ({"undecided": 0, "keep": 1, "ignore": 2}[self._contact_decision(item)], alias_low)
        if sort_c == "source":
            return (src_low, alias_low)
        if sort_c == "domain":
            return (doms_s == "", doms_s, alias_low)
        if sort_c == "phones":
            return (phones_s == "", phones_s, alias_low)
        if sort_c == "emails":
            return (emails_s == "", emails_s.lower(), alias_low)
        if sort_c == "count":
            return (cnt, alias_low)
        return (alias_low, src_low, doms_s, emails_s.lower(), phones_s)

    def _sync_contact_domain_dropdown(
        self, items_list: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """Met à jour le menu déroulant des domaines e-mail avec compteurs."""
        combo = getattr(self, "combo_contact_domain", None)
        var = getattr(self, "contact_domain_var", None)
        if combo is None or var is None:
            return
        source_items = items_list if items_list is not None else getattr(self, "contact_filter_items", [])
        counts: Dict[str, int] = {}
        no_domain_cnt: int = 0
        for it in source_items:
            doms = TreeviewTableHelper.extract_contact_domains(it.get("identifiers", []))
            if not doms:
                no_domain_cnt += 1
            for dom in doms:
                counts[dom] = counts.get(dom, 0) + 1
        sorted_doms = sorted(counts.items(), key=lambda pair: (-next(reversed(pair)), next(iter(pair))))
        options: List[str] = ["Tous domaines"]
        if no_domain_cnt > 0:
            options.append(f"Sans domaine ({no_domain_cnt})")
        options.extend(f"{dom} ({cnt})" for dom, cnt in sorted_doms)
        combo.configure(values=options)
        cur_sel: str = var.get()
        if cur_sel not in options:
            base_dom: str = next(iter(cur_sel.split(" (", 1)), "")
            matched = next((opt for opt in options if opt.startswith(f"{base_dom} (")), None)
            var.set(matched if matched else "Tous domaines")
    def _selected_domain_filter(self) -> str:
        """Retourne le nom de domaine actif (sans compteur) ou '__NONE__' / vide."""
        raw: str = self.contact_domain_var.get() if hasattr(self, "contact_domain_var") else ""  # type: ignore[attr-defined]
        if not raw or raw == "Tous domaines":
            return ""
        base: str = next(iter(raw.split(" (", 1)), "").strip().lower()
        return "__NONE__" if base == "sans domaine" else base

    def _iter_filtered_contacts(self) -> List[Tuple[int, Dict[str, Any]]]:
        """Retourne les (index_origine, item) correspondant aux filtres cumulatifs."""
        from doc_anonymizer.contact_grouping_service import ContactGroupingService

        query: str = (
            self.contact_filter_search_var.get().strip().lower()  # type: ignore[attr-defined]
            if hasattr(self, "contact_filter_search_var")
            else ""
        )
        view_mode: str = (
            self.contact_filter_view_var.get()  # type: ignore[attr-defined]
            if hasattr(self, "contact_filter_view_var")
            else "Tous"
        )
        group_mode: str = (
            self.contact_group_var.get()  # type: ignore[attr-defined]
            if hasattr(self, "contact_group_var")
            else "Tous types"
        )
        dom_filter: str = self._selected_domain_filter()
        min_msgs: int = self._get_contact_min_messages()
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        indexed = sorted(
            enumerate(items_list),
            key=lambda pair: self._contact_sort_key(next(reversed(pair))),
            reverse=getattr(self, "contact_sort_reverse", False),
        )
        filtered: List[Tuple[int, Dict[str, Any]]] = []
        for orig_idx, item in indexed:
            dec: str = self._contact_decision(item)
            is_grp: bool = ContactGroupingService.is_grouped_contact(item)
            is_disc: bool = bool(item.get("is_discovered"))
            if view_mode == "À trier" and dec != "undecided":
                continue
            if view_mode == "Gardés" and dec != "keep":
                continue
            if view_mode == "Mis de côté" and dec != "ignore":
                continue
            if view_mode == "Fusionnés" and not is_grp:
                continue
            if view_mode == "Découverts" and not is_disc:
                continue
            if group_mode == "Fusionnés" and not is_grp:
                continue
            if group_mode == "Non fusionnés" and is_grp:
                continue
            if group_mode == "Découverts" and not is_disc:
                continue
            if int(item.get("count", 0)) < min_msgs:
                continue
            doms = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
            if dom_filter == "__NONE__" and doms:
                continue
            if dom_filter and dom_filter != "__NONE__" and dom_filter not in doms:
                continue
            phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
                item.get("identifiers", [])
            )
            src_lbl: str = str(item.get("source_origin") or "Carnet")
            disp_s: str = str(item.get("display_name") or "")
            if self._matches_search_query(query, disp_s, src_lbl, ", ".join(doms), phones_s, emails_s):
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
        cols_lbl = {
            "keep": "STATUT", "alias": "CONTACT", "source": "SOURCE",
            "domain": "DOMAINE", "phones": "TÉLÉPHONE", "emails": "EMAIL", "count": "MESSAGES",
        }
        cur_c = getattr(self, "contact_sort_col", "alias")
        cur_r = getattr(self, "contact_sort_reverse", False)
        for col_id, base_lbl in cols_lbl.items():
            arrow: str = (" ▼" if cur_r else " ▲") if cur_c == col_id else ""
            tree.heading(
                col_id, text=f"{base_lbl}{arrow}",
                command=lambda c=col_id: self._sort_contacts_by_column(c),
            )
        items_list: List[Dict[str, Any]] = getattr(self, "contact_filter_items", [])
        self._sync_contact_domain_dropdown(items_list)
        undecided_tot = sum(1 for it in items_list if self._contact_decision(it) == "undecided")
        kept_tot = sum(1 for it in items_list if self._contact_decision(it) == "keep")
        ignored_tot = sum(1 for it in items_list if self._contact_decision(it) == "ignore")
        grouped_tot = sum(1 for it in items_list if ContactGroupingService.is_grouped_contact(it))
        disc_tot = sum(1 for it in items_list if it.get("is_discovered"))
        state_meta = {
            "undecided": ("? À trier", "undecided"),
            "keep": ("✓ Garder", "kept"),
            "ignore": ("✕ Mis de côté", "ignored"),
        }
        page_rows = self._paginate_and_update_controls(
            self._iter_filtered_contacts(), "contact_page_index",
            "contact_page_info_var", "btn_contact_prev_page", "btn_contact_next_page",
        )
        for orig_idx, item in page_rows:
            lbl_st, tag_st = state_meta[self._contact_decision(item)]
            src_s: str = str(item.get("source_origin") or "Carnet")
            doms_s = ", ".join(TreeviewTableHelper.extract_contact_domains(item.get("identifiers", [])))
            phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
                item.get("identifiers", [])
            )
            cnt_val = int(item.get("count", 0))
            raw_disp = str(item.get("display_name") or "")
            disp_lbl = f"⇄ {raw_disp}" if ContactGroupingService.is_grouped_contact(item) else raw_disp
            tree.insert(
                "", "end", iid=str(orig_idx),
                values=(
                    lbl_st, disp_lbl, src_s, doms_s, phones_s, emails_s,
                    f"{cnt_val} msg" if cnt_val > 0 else "—",
                ),
                tags=(tag_st,),
            )
        if reset_scroll:
            self._scroll_tree_to_top(tree)
        if hasattr(self, "contact_filter_summary_var"):
            self.contact_filter_summary_var.set(  # type: ignore[attr-defined]
                f"{undecided_tot} à trier • {kept_tot} gardé(s) • {ignored_tot} mis de côté "
                f"• {disc_tot} découvert(s) — {undecided_tot + kept_tot} conservé(s) sur {len(items_list)}."
            )
        if hasattr(self, "tabs_contact_view"):
            self.tabs_contact_view.set_option_labels({  # type: ignore[attr-defined]
                "Tous": f"Tous ({len(items_list)})",
                "À trier": f"À trier ({undecided_tot})",
                "Gardés": f"Gardés ({kept_tot})",
                "Mis de côté": f"Mis de côté ({ignored_tot})",
                "Fusionnés": f"Fusionnés ({grouped_tot})",
                "Découverts": f"Découverts ({disc_tot})",
            })
