# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Gestion de la fusion et de la défusion manuelle des fiches de contacts."""

import json
import os
import re
from typing import Any, Dict, List, Set, Tuple
from doc_anonymizer.text_utils import DocumentTextUtils


class ContactGroupingService:
    """Persiste et applique les fusions et défusions manuelles dans contacts_overrides.json."""

    def __init__(self, paths: Dict[str, str]) -> None:
        """Initialise le service avec les chemins du dossier actif."""
        self.paths: Dict[str, str] = paths
        self.overrides_file: str = os.path.join(
            paths["contacts_dir"], "contacts_overrides.json"
        )

    def load_overrides(self) -> Dict[str, Any]:
        """Charge les règles de fusion et de défusion depuis contacts_overrides.json."""
        default_data: Dict[str, Any] = {"merges": {}, "splits": {}}
        if not os.path.isfile(self.overrides_file):
            return default_data
        try:
            with open(self.overrides_file, "r", encoding="utf-8") as f_in:
                raw = json.load(f_in)
            if isinstance(raw, dict):
                merges = (
                    raw.get("merges") if isinstance(raw.get("merges"), dict) else {}
                )
                splits = (
                    raw.get("splits") if isinstance(raw.get("splits"), dict) else {}
                )
                return {"merges": dict(merges), "splits": dict(splits)}
        except (OSError, json.JSONDecodeError):
            pass
        return default_data

    def save_overrides(self, data: Dict[str, Any]) -> None:
        """Sauvegarde atomiquement les règles de fusion et de défusion."""
        os.makedirs(self.paths["contacts_dir"], exist_ok=True)
        payload: Dict[str, Any] = {
            "merges": data.get("merges", {}),
            "splits": data.get("splits", {}),
        }
        DocumentTextUtils.atomic_write_text(
            self.overrides_file,
            json.dumps(payload, ensure_ascii=False, indent=2),
        )

    @staticmethod
    def _norm_key(value: str) -> str:
        """Normalise un identifiant (e-mail, téléphone ou nom) pour indexation."""
        clean: str = str(value or "").lstrip("* ").strip()
        if not clean:
            return ""
        if "@" in clean:
            return DocumentTextUtils.normalize_identifier(clean)
        phone_norm: str = DocumentTextUtils.normalize_any_phone(clean)
        return phone_norm if phone_norm else DocumentTextUtils.normalize_word(clean)

    @staticmethod
    def _build_split_label_and_alias(
        base_name: str, base_alias: str, ident: str, index: int
    ) -> Tuple[str, str]:
        """Génère un libellé et un alias distincts pour chaque coordonnée défusionnée."""
        clean_id: str = ident.strip()
        suffix: str = f"#{index}"
        if "@" in clean_id:
            domain: str = clean_id.split("@", 1)[1].strip().lower()
            suffix = domain or suffix
        elif any(ch.isdigit() for ch in clean_id):
            digits: str = re.sub(r"\D", "", clean_id)
            suffix = f"fin {digits[-4:]}" if len(digits) >= 4 else clean_id
        disp_name: str = f"{base_name} ({suffix})"
        alias_root: str = base_alias.rstrip(".").strip() or base_name
        alias_val: str = f"{alias_root}-{index}" if index > 1 else f"{alias_root}-1"
        return disp_name, alias_val

    def split_contact_item(
        self, item: Dict[str, Any], all_items: List[Dict[str, Any]]
    ) -> int:
        """Éclate un contact multi-coordonnées en fiches individuelles distinctes."""
        idents: List[str] = [
            str(x).strip() for x in item.get("identifiers", []) if str(x).strip()
        ]
        if len(idents) < 2:
            return 0
        overrides = self.load_overrides()
        splits: Dict[str, Any] = overrides["splits"]
        merges: Dict[str, Any] = overrides["merges"]
        disp_low: str = str(item.get("display_name") or "").strip().lower()
        merges.pop(disp_low, None)

        base_name: str = re.sub(
            r"\s*\([^)]*\)\s*$", "", str(item.get("display_name") or "")
        ).strip()
        base_alias: str = str(item.get("alias") or base_name).strip()
        for idx, ident in enumerate(idents, start=1):
            nk: str = self._norm_key(ident)
            if not nk:
                continue
            new_disp, new_alias = self._build_split_label_and_alias(
                base_name, base_alias, ident, idx
            )
            splits[nk] = {
                "display_name": new_disp,
                "alias": new_alias,
                "identifier": ident,
            }
        self.save_overrides(overrides)
        self._sync_contacts_txt_rules(all_items, overrides)
        return len(idents)

    @staticmethod
    def is_grouped_contact(item: Dict[str, Any]) -> bool:
        """Indique si une fiche regroupe plusieurs coordonnées ou provient d'une fusion."""
        if item.get("is_merged"):
            return True
        idents = [str(x).strip() for x in item.get("identifiers", []) if str(x).strip()]
        return len(idents) >= 2

    def merge_contact_items(
        self,
        selected_items: List[Dict[str, Any]],
        target_name: str,
        all_items: List[Dict[str, Any]],
    ) -> str:
        """Fusionne plusieurs fiches contacts sous un même nom et alias unifié."""
        if len(selected_items) < 2:
            return ""
        clean_name: str = (
            target_name.strip()
            or str(next(iter(selected_items)).get("display_name") or "").strip()
        )
        if not clean_name:
            return ""
        from doc_anonymizer.contact_csv_importer import build_person_initial_alias

        alias_val: str = build_person_initial_alias("", "", fallback=clean_name)
        overrides = self.load_overrides()
        splits: Dict[str, Any] = overrides["splits"]
        merges: Dict[str, Any] = overrides["merges"]
        collected_ids: List[str] = []
        seen_norms: Set[str] = set()
        for it in selected_items:
            old_low: str = str(it.get("display_name") or "").strip().lower()
            if old_low in merges:
                for prev_id in merges.pop(old_low).get("identifiers", []):
                    nk = self._norm_key(prev_id)
                    if nk and nk not in seen_norms:
                        seen_norms.add(nk)
                        collected_ids.append(prev_id)
            for ident in it.get("identifiers", []):
                nk = self._norm_key(ident)
                splits.pop(nk, None)
                if nk and nk not in seen_norms:
                    seen_norms.add(nk)
                    collected_ids.append(str(ident).strip())
            name_nk: str = self._norm_key(str(it.get("display_name") or ""))
            if name_nk and name_nk not in seen_norms:
                seen_norms.add(name_nk)
                collected_ids.append(str(it.get("display_name") or "").strip())

        merges[clean_name.lower()] = {
            "display_name": clean_name,
            "alias": alias_val,
            "identifiers": collected_ids,
        }
        self.save_overrides(overrides)
        self._sync_contacts_txt_rules(all_items, overrides)
        return clean_name

    def apply_overrides_to_items(
        self, items: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Applique les défusions puis les fusions sur la liste brute des contacts."""
        overrides = self.load_overrides()
        splits: Dict[str, Any] = overrides.get("splits", {})
        merges: Dict[str, Any] = overrides.get("merges", {})
        working: List[Dict[str, Any]] = []
        for it in items:
            rem_idents: List[str] = []
            for ident in it.get("identifiers", []):
                nk: str = self._norm_key(ident)
                if nk in splits:
                    sp = splits[nk]
                    working.append(
                        {
                            **it,
                            "display_name": str(
                                sp.get("display_name") or it["display_name"]
                            ),
                            "alias": str(sp.get("alias") or it["alias"]),
                            "identifiers": [str(sp.get("identifier") or ident)],
                            "is_merged": False,
                        }
                    )
                else:
                    rem_idents.append(ident)
            if rem_idents or not it.get("identifiers"):
                working.append({**it, "identifiers": rem_idents})

        if not merges:
            return sorted(
                working, key=lambda x: str(x.get("display_name") or "").lower()
            )

        id_to_merge: Dict[str, str] = {}
        for m_key, m_info in merges.items():
            for raw_id in m_info.get("identifiers", []):
                nk = self._norm_key(raw_id)
                if nk:
                    id_to_merge[nk] = m_key

        merged_buckets: Dict[str, Dict[str, Any]] = {}
        final_list: List[Dict[str, Any]] = []
        for it in working:
            matched_m: str = id_to_merge.get(
                self._norm_key(str(it.get("display_name") or "")), ""
            )
            if not matched_m:
                for ident in it.get("identifiers", []):
                    if cand_m := id_to_merge.get(self._norm_key(ident), ""):
                        matched_m = cand_m
                        break
            if not matched_m:
                final_list.append(it)
                continue
            m_info = merges[matched_m]
            bucket = merged_buckets.setdefault(
                matched_m,
                {
                    "display_name": str(
                        m_info.get("display_name") or it["display_name"]
                    ),
                    "alias": str(m_info.get("alias") or it["alias"]),
                    "identifiers": [],
                    "count": 0,
                    "decision": it.get("decision", "undecided"),
                    "selected": bool(it.get("selected", True)),
                    "is_merged": True,
                },
            )
            bucket["count"] = int(bucket["count"]) + int(it.get("count", 0))
            for ident in it.get("identifiers", []):
                if ident not in bucket["identifiers"]:
                    bucket["identifiers"].append(ident)

        final_list.extend(merged_buckets.values())
        return sorted(
            final_list, key=lambda x: str(x.get("display_name") or "").lower()
        )

    def _sync_contacts_txt_rules(
        self, items: List[Dict[str, Any]], overrides: Dict[str, Any]
    ) -> None:
        """Met à jour contacts.txt avec les alias défusionnés ou fusionnés."""
        contacts_txt: str = self.paths.get("contacts_file", "")
        if not contacts_txt:
            return
        rules: Dict[str, str] = {}
        if os.path.isfile(contacts_txt):
            try:
                with open(contacts_txt, "r", encoding="utf-8", errors="ignore") as f_in:
                    for raw_ln in f_in:
                        ln: str = raw_ln.strip()
                        if ln and not ln.startswith("#") and "=" in ln:
                            lk, rv = [x.strip() for x in ln.split("=", 1)]
                            if lk and rv:
                                rules[lk] = rv
            except OSError:
                pass
        for sp in overrides.get("splits", {}).values():
            ident_v: str = str(sp.get("identifier") or "").strip()
            alias_v: str = str(sp.get("alias") or "").strip()
            if ident_v and alias_v:
                rules[ident_v] = alias_v
        for m_info in overrides.get("merges", {}).values():
            disp_v: str = str(m_info.get("display_name") or "").strip()
            alias_v = str(m_info.get("alias") or "").strip()
            if disp_v and alias_v:
                rules[disp_v] = alias_v
            for ident_v in m_info.get("identifiers", []):
                if ident_v and alias_v:
                    rules[str(ident_v).strip()] = alias_v
        _ = items
        os.makedirs(os.path.dirname(contacts_txt), exist_ok=True)
        DocumentTextUtils.atomic_write_text(
            contacts_txt,
            "".join(
                f"{k} = {v}\n"
                for k, v in sorted(rules.items(), key=lambda x: next(iter(x)).lower())
            ),
        )
