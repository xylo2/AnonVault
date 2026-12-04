# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Pont vers TextAnonymizer et l'enrichissement NER (chargement paresseux)."""
import logging
import os
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple
from doc_anonymizer.contact_rules import ContactRule
from doc_anonymizer.model_paths import get_spacy_local_model_dir

logger = logging.getLogger("doc_anonymizer.text_bridge")
_NER_CACHE: Dict[str, Any] = {}
_TEXT_ANON_CLS: Optional[Any] = None


def _get_text_anonymizer_cls() -> Any:
    """Charge TextAnonymizer uniquement à la demande pour accélérer le démarrage."""
    global _TEXT_ANON_CLS
    if _TEXT_ANON_CLS is None:
        from text_anonymizer import TextAnonymizer  # type: ignore[import-untyped]
        _TEXT_ANON_CLS = TextAnonymizer
    return _TEXT_ANON_CLS


def _resolve_spacy_model_target(model_name: str) -> str:
    """Résout le chemin local hors-ligne du modèle spaCy si disponible."""
    local_dir: str = get_spacy_local_model_dir(model_name)
    if local_dir and os.path.isfile(os.path.join(local_dir, "config.cfg")):
        return local_dir
    return model_name


def load_ner_engine(use_ner: bool, model_name: str) -> Any:
    """Charge et met en cache le moteur NER spaCy."""
    if not use_ner:
        return None
    target_model: str = _resolve_spacy_model_target(model_name)
    if target_model in _NER_CACHE:
        return _NER_CACHE[target_model]
    try:
        import spacy  # type: ignore[import-untyped]

        nlp = spacy.load(target_model)
        _NER_CACHE[target_model] = nlp
        return nlp
    except Exception as exc:  # pylint: disable=broad-exception-caught
        logger.warning("Moteur spaCy '%s' indisponible (%s).", target_model, exc)
        _NER_CACHE[target_model] = None
        return None
def apply_text_anonymization(
    text: str,
    rules: Sequence[ContactRule],
    use_ner: bool = True,
    spacy_model: str = "fr_core_news_lg",
    mask_style: str = "brackets",
    protected_terms: Optional[Sequence[str]] = None,
) -> Tuple[str, Dict[str, str], Dict[str, str]]:
    """Anonymise un texte en combinant règles de contacts et détection NER."""
    if not text or not text.strip():
        return text, {}, {}
    nlp = load_ner_engine(use_ner, spacy_model)
    cls_ta = _get_text_anonymizer_cls()
    engine = cls_ta(
        rules=list(rules),
        nlp=nlp,
        mask_style=mask_style,
        protected_terms=list(protected_terms or []),
    )
    return engine.anonymize_text(text)


def extract_ner_person_candidates(
    texts: Sequence[str],
    spacy_model: str = "fr_core_news_lg",
    excluded_terms: Optional[Sequence[str]] = None,
) -> List[str]:
    """Détecte des noms de personnes candidats via spaCy pour l'auto-découverte."""
    nlp = load_ner_engine(True, spacy_model)
    if nlp is None:
        return []
    excl_low = {str(t).strip().lower() for t in (excluded_terms or []) if str(t).strip()}
    found: List[str] = []
    seen: set[str] = set()
    for raw in texts:
        snippet: str = str(raw or "").strip()
        if not snippet:
            continue
        doc = nlp(snippet[:20000])
        for ent in getattr(doc, "ents", ()):
            if getattr(ent, "label_", "") != "PER":
                continue
            cand: str = re.sub(r"\s+", " ", ent.text).strip(" ,.;:!?\"'()[]")
            low: str = cand.lower()
            if len(cand) < 3 or low in excl_low or low in seen:
                continue
            seen.add(low)
            found.append(cand)
    return found
