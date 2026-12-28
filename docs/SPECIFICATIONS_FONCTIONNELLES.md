# Spécifications fonctionnelles validées — AnonVault

Ce document recense l'ensemble des arbitrages fonctionnels et
règles métier validés. Toute décision inscrite ici fait foi et
ne doit plus être remise en question lors des sessions suivantes.

---

## 1. Étape 2 — Carnets & Contacts

### 1.1 Filtre par domaine e-mail
* **Règle validée (Option A)** :
  * Le menu déroulant des domaines affiche **`Tous domaines`**,
    puis **`Sans domaine (N)`** (si au moins un contact n'a pas
    d'adresse e-mail).
  * Les domaines présents sur **au moins 2 contacts** (dans la
    limite des **15 domaines les plus fréquents**) sont listés
    individuellement avec leur compteur (`domaine.fr (N)`).
  * Tous les domaines restants (domaines isolés à 1 seul contact
    ou au-delà du top 15) sont regroupés sous une catégorie
    unique **`Autres domaines (N)`**, tout en restant accessibles
    individuellement via la barre de recherche textuelle.

### 1.2 Séparation et cumul des filtres de Statut et de Type
* **Règle validée (Option A)** :
  * **Rangée d'onglets (Statut uniquement)** : **`Tous (N)`** |
    **`À trier (N)`** | **`Gardés (N)`** | **`Mis de côté (N)`**.
  * **Menu déroulant de type (cumulatif avec l'onglet actif)** :
    **`Tous types`** | **`Carnets initiaux`** | **`Découverts`**

    | **`Fusionnés`** | **`Non fusionnés`**.
  * Les compteurs des onglets reflètent les totaux par statut,
    et les deux critères (statut + type + domaine + volume +
    recherche texte) s'appliquent simultanément.

---

## 2. Gestion des dossiers & Paramètres

### 2.1 Profils d'anonymisation réutilisables (Export / Import)
* **Règle validée (Option B)** :
  * Un profil exportable/importable (fichier `.json`) embarque :
    1. Les règles manuelles (`contacts_manuels.txt`).
    2. Les mots exclus du dossier (`mots_exclus_dossier.txt`).
    3. Les réglages d'anonymisation et d'extraction de
       `config.ini` (dates de naissance masquées, lieux
       supplémentaires, balises numérotées, options
       NIR/IBAN/adresses/URLs, OCR, diarisation, modèle Whisper)
       — **à l'exclusion** du sel cryptographique `.secret_salt`
       propre à chaque dossier.
    4. Les décisions de tri des contacts
       (`contacts_decisions.json` : contacts *Gardés* et *Mis de
       côté*), fusionnées sans écraser les décisions déjà prises
       dans le dossier cible.
### 2.2 Diagnostic de santé au démarrage (OCR & Transcription vocale)
* **Règle validée (Option A)** :
  * Le contrôle de disponibilité des moteurs hors-ligne (`rapidocr`
    / OCR et `audio_transcriber` / `faster-whisper`) s'exécute
    de manière **silencieuse et non bloquante** en arrière-plan
    au démarrage (sans pop-up ni bandeau bloquant à l'accueil).
  * L'état réel de chaque moteur (*Opérationnel* ou *Module
    manquant* avec indication d'installation) est affiché
    directement dans la fenêtre **Paramètres du dossier**, et
    une alerte ciblée n'est émise que si un fichier image/scan
    ou audio/vidéo est effectivement soumis au traitement sans le
    moteur requis.

### 2.3 Réactivité UI & persistance de navigation entre étapes
* **Règle validée (Option A)** :
  * Le chargement des contacts (Étape 2), le calcul d'empreintes
    SHA-256 des doublons, l'export du Pack Avocat Nominatif et
    l'analyse de désanonymisation IA (Étape 9) s'exécutent en
    thread secondaire avec notification dans la barre globale
    d'arrière-plan, et l'audit résiduel met en cache les
    transcriptions lues.
  * Chaque écran d'étape conserve son état en mémoire tant que le
    dossier reste ouvert (recherche saisie, page affichée et
    lignes sélectionnées intactes lors d'un aller-retour entre
    deux étapes), et n'est réinitialisé que lors du changement
    de dossier.

---

## 3. Étapes 1 & 4 — Aperçu rapide des pièces et messageries

### 3.1 Action au double-clic et au clavier (Étapes 1 & 4)
* **Règle validée (Option A)** :
  * **Étape 1 (Dépôt des pièces)** : le **double-clic** ou la
    touche **`Entrée`** sur un fichier référencé ouvre une modale
    d'aperçu rapide des **20 premières lignes** extraites (lecture
    seule).
  * **Étape 4 (Messageries & Chats)** : le **double-clic** ou la
    touche **`Entrée`** sur une conversation ouvre la fenêtre
    d'aperçu des messages (`ChatConversationPreviewDialog`, dotée
    des boutons **✓ Garder** et **✕ Ignorer**), tandis que la
    touche **`Espace`** continue de basculer directement le
    statut (`✓ Garder` ↔ `✕ Ignorer`) dans le tableau.

---

## 4. Navigation clavier & Accessibilité

### 4.1 Raccourcis de tri rapide (`Ctrl+G` / `Ctrl+I` / `Ctrl+U`)
* **Règle validée (Mélange A + B)** :
  * Sur les tableaux de tri (Étapes 2 Contacts, 3 SMS et 4
    Messageries), les combinaisons **`Ctrl+G`** (Garder),
    **`Ctrl+I`** (Ignorer / Mettre de côté) et **`Ctrl+U`**
    (Remettre à trier, Étape 2) s'appliquent en lot aux lignes
    sélectionnées **uniquement lorsque le tableau a le focus**.
  * La touche **`F1`** ouvre depuis n'importe quel écran une
    modale d'aide-mémoire listant tous les raccourcis clavier.

### 4.2 Thèmes « Contraste élevé » (Clair et Sombre)
* **Règle validée (Option A + B)** :
  * Un bouton **`Contraste élevé...`** dans la barre latérale
    ouvre un menu proposant : **Standard**, **Contraste élevé
    clair** (`#FFFFFF` / `#000000`) et **Contraste élevé sombre**
    (`#000000` / `#FFFFFF` / `#FACC15`), mémorisé dans
    `.ui_preferences.json`.

---

## 5. Découpage des lots de sortie IA (Étapes 6 & 8)

### 5.1 Sélecteur de volume de lot à l'Étape 6 (Option B)
* **Règle validée (Option B)** :
  * Sur l'écran **Étape 6 — Extraction et traitement** (uniquement
    en **Mode IA**), un menu déroulant propose 3 gabarits fixes :
    **`Lot léger (~25 000 tokens)`**, **`Lot standard (~60 000 tokens)`**
    *(par défaut)* et **`Grand contexte (~150 000 tokens)`**.
  * La saisie d'un plafond personnalisé en tokens reste réservée à
    la fenêtre **Paramètres du dossier**.

### 5.2 Budget par dossier `batch_XX/` et scission propre (Option A)
* **Règle validée (Option A)** :
  * Chaque répertoire `batch_XX/` cumule des fichiers anonymisés
    jusqu'à atteindre le budget global en tokens sélectionné, puis
    bascule sur le répertoire suivant.
  * Lorsqu'une pièce unique dépasse le budget d'un lot, elle est
    scindée automatiquement en parties numérotées (`_partie_01.txt`,
    `_partie_02.txt`...) en coupant uniquement entre deux messages,
    e-mails ou paragraphes (jamais au milieu d'un échange), avec
    répétition de l'en-tête source en tête de chaque partie.

### 5.3 Exploitation des lots par dossier à l'Étape 8 (Option A)
* **Règle validée (Option A)** :
  * L'Étape 8 liste chaque répertoire `batch_XX/` généré avec son
    nombre de fichiers et son **poids estimé en tokens**, ainsi que
    deux actions directes : **« Ouvrir le dossier »** et **« Copier
    la requête IA avec ce lot »** (pré-remplissant le modèle de
    requête choisi avec la référence exacte du lot).

---

## 6. Fonctionnalités explicitement abandonnées

### 6.1 Journal d'audit horodaté des actions utilisateur
* **Statut : Abandonné** — Ne pas implémenter de journal
  d'historique des actions utilisateur (`audits/user_actions.log`).
