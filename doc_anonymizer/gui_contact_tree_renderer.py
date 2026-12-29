# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Rendu et mise à jour des compteurs du tableau des contacts (Étape 2)."""

import os
from typing import Any, Callable, Dict, List
from contact_normalizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.email_archive_scanner import EmailArchiveIndexCache
from doc_anonymizer.gui_contact_table_helpers import contact_decision
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper

_STATUS_META = {
    "undecided": ("? À trier", "undecided"),
    "keep": ("✓ Garder", "kept"),
    "ignore": ("✕ Mis de côté", "ignored"),
}


def _configure_contact_tree_headers(
    host: Any, tree: Any, on_sort_col: Callable[[str], None]
) -> None:
    """Configure les tags de couleur et en-têtes triables du Treeview."""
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
    cur_c = getattr(host, "contact_sort_col", "alias")
    cur_r = getattr(host, "contact_sort_reverse", False)
    for col_id, base_lbl in cols_lbl.items():
        arrow: str = (" ▼" if cur_r else " ▲") if cur_c == col_id else ""
        tree.heading(
            col_id,
            text=f"{base_lbl}{arrow}",
            command=lambda c=col_id: on_sort_col(c),
        )


def render_contacts_treeview(
    host: Any,
    tree: Any,
    items_list: List[Dict[str, Any]],
    on_sort_col: Callable[[str], None],
) -> None:
    """Peuple les en-têtes et lignes de la page courante des contacts."""
    _configure_contact_tree_headers(host, tree, on_sort_col)
    page_rows = host._paginate_and_update_controls(
        host._iter_filtered_contacts(),
        "contact_page_index",
        "contact_page_info_var",
        "btn_contact_prev_page",
        "btn_contact_next_page",
    )
    for orig_idx, item in page_rows:
        lbl_st, tag_st = _STATUS_META[contact_decision(item)]
        idents = item.get("identifiers", [])
        doms_s = ", ".join(TreeviewTableHelper.extract_contact_domains(idents))
        phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(idents)
        cnt_val = int(item.get("count", 0))
        raw_disp = str(item.get("display_name") or "")
        is_grp = ContactGroupingService.is_grouped_contact(item)
        disp_lbl = f"⇄ {raw_disp}" if is_grp else raw_disp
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


def update_contacts_summary_and_tabs(
    host: Any, items_list: List[Dict[str, Any]]
) -> None:
    """Met à jour le résumé textuel (avec bilan archives) et les onglets."""
    u_tot = sum(1 for it in items_list if contact_decision(it) == "undecided")
    k_tot = sum(1 for it in items_list if contact_decision(it) == "keep")
    i_tot = sum(1 for it in items_list if contact_decision(it) == "ignore")
    g_tot = sum(1 for it in items_list if ContactGroupingService.is_grouped_contact(it))
    d_tot = sum(1 for it in items_list if it.get("is_discovered"))
    if hasattr(host, "contact_filter_summary_var"):
        ini_p: str = host.current_ini_var.get()
        ws_dir: str = os.path.dirname(os.path.abspath(ini_p)) if ini_p else ""
        mail_sum: str = EmailArchiveIndexCache.get_last_scan_summary(ws_dir)
        suffix: str = f" | {mail_sum}" if mail_sum else ""
        host.contact_filter_summary_var.set(
            f"{u_tot} à trier • {k_tot} gardé(s) • {i_tot} mis de côté • "
            f"{d_tot} découvert(s) — {u_tot + k_tot} conservé(s) sur"
            f" {len(items_list)}.{suffix}"
        )
    if hasattr(host, "tabs_contact_view"):
        host.tabs_contact_view.set_option_labels(
            {
                "Tous": f"Tous ({len(items_list)})",
                "À trier": f"À trier ({u_tot})",
                "Gardés": f"Gardés ({k_tot})",
                "Mis de côté": f"Mis de côté ({i_tot})",
                "Fusionnés": f"Fusionnés ({g_tot})",
                "Découverts": f"Découverts ({d_tot})",
            }
        )
