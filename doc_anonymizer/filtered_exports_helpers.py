# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A
"""Primitives de filtrage JSON et d'identité pour FilteredExportsBuilder."""

from typing import Any, Optional, Set
from doc_anonymizer.text_utils import DocumentTextUtils


def is_identity_allowed(
    raw_name: str,
    raw_email: str,
    allowed_emails: Optional[Set[str]],
    allowed_names: Optional[Set[str]],
) -> bool:
    """Indique si un expéditeur/participant est autorisé par la liste blanche."""
    if allowed_emails is None and allowed_names is None:
        return True
    if raw_email and allowed_emails is not None:
        if DocumentTextUtils.normalize_identifier(raw_email) in allowed_emails:
            return True
    if raw_name and allowed_names is not None:
        norm_n: str = DocumentTextUtils.normalize_word(raw_name)
        if norm_n in allowed_names:
            return True
        if any(
            norm_n in allowed or allowed in norm_n
            for allowed in allowed_names
            if len(allowed) >= 4
        ):
            return True
    return False


def filter_json_chat_payload(
    data: Any,
    allowed_emails: Optional[Set[str]],
    allowed_names: Optional[Set[str]],
) -> tuple[Any, int]:
    """Filtre les messages JSON (Google Chat, Messenger, Teams, Signal)."""
    if isinstance(data, dict) and isinstance(data.get("messages"), list):
        kept_msgs = []
        for msg in data["messages"]:
            if not isinstance(msg, dict):
                continue
            creator = msg.get("creator") if isinstance(msg.get("creator"), dict) else {}
            sender: str = str(
                msg.get("sender_name")
                or msg.get("sourceName")
                or msg.get("author")
                or creator.get("name")
                or ""
            ).strip()
            mail: str = str(msg.get("email") or creator.get("email") or "").strip()
            if is_identity_allowed(sender, mail, allowed_emails, allowed_names):
                kept_msgs.append(msg)
        return {**data, "messages": kept_msgs}, len(kept_msgs)
    if isinstance(data, list):
        kept_list = []
        for item in data:
            if not isinstance(item, dict):
                continue
            from_u = (
                (item.get("from") or {}).get("user")
                if isinstance(item.get("from"), dict)
                else {}
            )
            sender = str(
                item.get("imdisplayname") or (from_u or {}).get("displayName") or ""
            ).strip()
            mail = str((from_u or {}).get("userPrincipalName") or "").strip()
            if is_identity_allowed(sender, mail, allowed_emails, allowed_names):
                kept_list.append(item)
        return kept_list, len(kept_list)
    return data, 0
