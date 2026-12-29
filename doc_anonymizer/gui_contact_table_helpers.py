# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Helpers purs de tri, filtrage et domaines pour le tableau des contacts."""

from typing import Any, Callable, Dict, List, Tuple
from contact_normalizer.contact_grouping_service import ContactGroupingService
from doc_anonymizer.gui_table_helpers import TreeviewTableHelper


def contact_decision(item: Dict[str, Any]) -> str:
    """Retourne l'état tri-state d'un contact ('undecided', 'keep', 'ignore')."""
    dec: str = str(item.get("decision") or "")
    if dec in {"undecided", "keep", "ignore"}:
        return dec
    return "keep" if item.get("selected", True) else "ignore"


def build_contact_sort_key(item: Dict[str, Any], sort_col: str) -> Tuple[Any, ...]:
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
    if sort_col == "keep":
        order = {"undecided": 0, "keep": 1, "ignore": 2}
        return (order[contact_decision(item)], alias_low)
    if sort_col == "source":
        return (src_low, alias_low)
    if sort_col == "domain":
        return (doms_s == "", doms_s, alias_low)
    if sort_col == "phones":
        return (phones_s == "", phones_s, alias_low)
    if sort_col == "emails":
        return (emails_s == "", emails_s.lower(), alias_low)
    if sort_col == "count":
        return (cnt, alias_low)
    return (alias_low, src_low, doms_s, emails_s.lower(), phones_s)


def build_domain_dropdown_options(items_list: List[Dict[str, Any]]) -> List[str]:
    """Construit la liste triée des domaines e-mail avec compteurs."""
    counts: Dict[str, int] = {}
    no_domain_cnt: int = 0
    for it in items_list:
        doms = TreeviewTableHelper.extract_contact_domains(it.get("identifiers", []))
        if not doms:
            no_domain_cnt += 1
        for dom in doms:
            counts[dom] = counts.get(dom, 0) + 1
    sorted_doms = sorted(
        counts.items(), key=lambda pair: (-next(reversed(pair)), next(iter(pair)))
    )
    options: List[str] = ["Tous domaines"]
    if no_domain_cnt > 0:
        options.append(f"Sans domaine ({no_domain_cnt})")
    options.extend(f"{dom} ({cnt})" for dom, cnt in sorted_doms)
    return options


def _matches_contact_filters(
    item: Dict[str, Any], filters: Dict[str, Any], matches_fn: Callable[..., bool]
) -> bool:
    """Vérifie si une fiche contact satisfait l'ensemble des filtres actifs."""
    dec: str = contact_decision(item)
    is_grp: bool = ContactGroupingService.is_grouped_contact(item)
    is_disc: bool = bool(item.get("is_discovered"))
    view_m: str = str(filters.get("view_mode") or "Tous")
    grp_m: str = str(filters.get("group_mode") or "Tous types")
    if (view_m == "À trier" and dec != "undecided") or (
        view_m == "Gardés" and dec != "keep"
    ):
        return False
    if (view_m == "Mis de côté" and dec != "ignore") or (
        view_m == "Fusionnés" and not is_grp
    ):
        return False
    if (view_m == "Découverts" and not is_disc) or (
        grp_m == "Fusionnés" and not is_grp
    ):
        return False
    if (grp_m == "Non fusionnés" and is_grp) or (grp_m == "Découverts" and not is_disc):
        return False
    if int(item.get("count", 0)) < int(filters.get("min_msgs", 0)):
        return False
    doms = TreeviewTableHelper.extract_contact_domains(item.get("identifiers", []))
    dom_f: str = str(filters.get("dom_filter") or "")
    if (dom_f == "__NONE__" and doms) or (
        dom_f and dom_f != "__NONE__" and dom_f not in doms
    ):
        return False
    phones_s, emails_s = TreeviewTableHelper.split_contact_identifiers(
        item.get("identifiers", [])
    )
    return matches_fn(
        str(filters.get("query") or ""),
        str(item.get("display_name") or ""),
        str(item.get("source_origin") or "Carnet"),
        ", ".join(doms),
        phones_s,
        emails_s,
    )


def filter_and_sort_contacts(
    items_list: List[Dict[str, Any]],
    filters: Dict[str, Any],
    matches_fn: Callable[..., bool],
) -> List[Tuple[int, Dict[str, Any]]]:
    """Filtre et trie les fiches contacts selon les critères cumulatifs."""
    sort_col: str = str(filters.get("sort_col") or "alias")
    sort_rev: bool = bool(filters.get("sort_rev", False))
    indexed = sorted(
        enumerate(items_list),
        key=lambda pair: build_contact_sort_key(next(reversed(pair)), sort_col),
        reverse=sort_rev,
    )
    return [
        (orig_idx, item)
        for orig_idx, item in indexed
        if _matches_contact_filters(item, filters, matches_fn)
    ]
