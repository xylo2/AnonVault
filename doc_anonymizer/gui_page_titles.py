# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Titres et sous-titres des étapes de navigation de l'interface."""

from typing import Dict, Tuple

PAGE_TITLES: Dict[str, Tuple[str, str]] = {
    "gate": (
        "Accueil — Engagement de vigilance humaine & Choix du dossier",
        "Lisez l'engagement de relecture et ouvrez ou créez un dossier.",
    ),
    "documents": (
        "Déposer ou référencer toutes vos pièces",
        "Ajoutez fichiers ou dossiers (PDF, Word, SMS, chats, mails, audios).",
    ),
    "duplicates": (
        "Vérifier les fichiers en double détectés",
        "Décochez les copies exactes à ignorer avant le traitement.",
    ),
    "setup": (
        "Vérifier les carnets détectés et les contacts à anonymiser",
        "Triez vos contacts (À trier / Garder / Mis de côté).",
    ),
    "sms": (
        "Vérifier les exports SMS détectés et filtrer les numéros",
        "Les exports SMS (.xml) sont détectés automatiquement.",
    ),
    "chats": (
        "Vérifier les messageries et courriels, et filtrer les fils",
        "Chats (WhatsApp, Signal, Messenger, Google Chat, Teams) et courriels.",
    ),
    "mode": (
        "Choisir l'objectif : Pré-analyse IA ou Transmission Avocat",
        "Anonymisation complète pour IA ou recueil nominatif Avocat.",
    ),
    "run": (
        "Lancer le traitement et suivre l'avancement",
        "Cliquez sur le bouton principal : préparation étape par étape.",
    ),
    "audit": (
        "Contrôle qualité humain (noms propres restants)",
        "Vérifiez les noms visibles : masquez ou ignorez faux positifs.",
    ),
    "contacts_export": (
        "Exporter un carnet de contacts nettoyé (facultatif)",
        "Exportez vos contacts retenus vers Gmail, Apple ou Outlook.",
    ),
    "export": (
        "Consulter les résultats et exporter pour l'IA",
        "Ouvrez le dossier des résultats ou copiez une requête IA.",
    ),
    "deanon": (
        "Désanonymiser les documents retournés par l'IA",
        "Restituez les vraies identités dans la réponse de l'IA.",
    ),
    "dossier_builder": (
        "Constituer un dossier complet depuis le compte-rendu IA",
        "Assemblez compte-rendu désanonymisé, bordereau et pièces.",
    ),
}
