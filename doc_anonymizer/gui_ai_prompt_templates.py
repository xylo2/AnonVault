# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Modèles de requêtes juridiques et médicales prêtes à copier."""

from typing import List, Tuple

AI_PROMPT_TEMPLATES: List[Tuple[str, str]] = [
    (
        "1. Dossier AnonVault / MDPH / Santé (chronologie & retentissement)",
        "Tu es un assistant spécialisé en droit médico-social.\n"
        "Analyse les pièces anonymisées ci-dessous et fournis :\n"
        "1) Une frise chronologique détaillée des faits médicaux.\n"
        "2) Les difficultés fonctionnelles et besoins de compensation.\n"
        "3) Les incohérences ou pièces manquantes à compléter.\n"
        "4) La liste exacte des fichiers (# SOURCE TRANSCRIPTION : ...).",
    ),
    (
        "2. Prud'hommes / Droit du travail (faits, alertes & manquements)",
        "Tu es un assistant spécialisé en droit du travail français.\n"
        "Analyse les échanges et documents anonymisés ci-dessous :\n"
        "1) Chronologie précise des faits, alertes et décisions.\n"
        "2) Éléments matériels caractérisant d'éventuels manquements.\n"
        "3) Points à clarifier ou pièces complémentaires à réunir.\n"
        "4) Liste exacte des fichiers (# SOURCE TRANSCRIPTION : ...).",
    ),
    (
        "3. Affaires familiales / Protection de l'enfance (JAF / JE)",
        "Tu es un assistant spécialisé en droit de la famille.\n"
        "Synthétise objectivement les pièces anonymisées ci-dessous :\n"
        "1) Chronologie des événements concernant l'enfant.\n"
        "2) Faits objectifs relatifs à l'intérêt supérieur de l'enfant.\n"
        "3) Liste exacte des fichiers (# SOURCE TRANSCRIPTION : ...).",
    ),
    (
        "4. Contentieux civil / locatif / consommation",
        "Analyse de manière factuelle les documents anonymisés :\n"
        "1) Chronologie des engagements, incidents et relances.\n"
        "2) Tableau des sommes, préjudices et justificatifs associés.\n"
        "3) Liste exacte des fichiers (# SOURCE TRANSCRIPTION : ...).",
    ),
    (
        "5. Détection des contradictions et chronologie comparative",
        "Compare l'ensemble des déclarations, courriels, SMS et chats.\n"
        "Relève uniquement les faits datés et contradictions.\n"
        "Termine par la liste (# SOURCE TRANSCRIPTION : ...).",
    ),
    (
        "6. Synthèse neutre et structurée (tous dossiers)",
        "Rédige une synthèse claire et neutre des documents :\n"
        "1) Résumé exécutif en 10 lignes.\n"
        "2) Chronologie complète des événements datés.\n"
        "3) Liste des fichiers probants (# SOURCE TRANSCRIPTION : ...).",
    ),
]
