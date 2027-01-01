# Spécifications fonctionnelles validées — AnonVault

Ce document recense l'ensemble des arbitrages fonctionnels et
règles métier validés. Toute décision inscrite ici fait foi et
ne doit plus être remise en question lors des sessions suivantes.

---

## 1. Étapes 1 & 2 — Dépôt, Période utile, Carnets & Contacts

### 1.0 Pré-filtrage par plage de dates dès le dépôt (Étape 1)
* **Règle validée (Option A)** :
  * L'écran **Étape 1 — Dépôt des pièces** affiche un sélecteur
    **'Période utile du dossier : Du ... au ...'** synchronisé
    avec 'config.ini' ('date_from' / 'date_to').
  * Les messages et pièces situés en dehors de cette plage sont
    ignorés dès l'indexation et l'extraction afin de réduire le
    volume à trier aux étapes suivantes.

### 1.1 Filtre par domaine e-mail & Tri groupé par domaine
* **Règle validée (Option A)** :
  * Le menu déroulant des domaines affiche 'Tous domaines',
    puis 'Sans domaine (N)' (si au moins un contact n'a pas
    d'adresse e-mail).
  * Les domaines présents sur **au moins 2 contacts** (dans la
    limite des **15 domaines les plus fréquents**) sont listés
    individuellement avec leur compteur ('domaine.fr (N)').
  * Tous les domaines restants (domaines isolés à 1 seul contact
    ou au-delà du top 15) sont regroupés sous une catégorie
    unique 'Autres domaines (N)', tout en restant accessibles
    individuellement via la barre de recherche textuelle.
  * Le menu contextuel (clic droit) d'un contact possédant une
    adresse e-mail propose les actions groupées **'Garder tout le
    domaine @... (N)'** et **'Écarter tout le domaine @... (N)'**
    afin de classer en un clic tous les contacts de la même
    organisation sans modifier le filtre actif.

### 1.2 Séparation et cumul des filtres de Statut et de Type
* **Règle validée (Option A)** :
  * **Rangée d'onglets (Statut uniquement)** : 'Tous (N)' |
    'À trier (N)' | 'Gardés (N)' | 'Mis de côté (N)'.
  * **Menu déroulant de type (cumulatif avec l'onglet actif)** :
    'Tous types' | 'Carnets initiaux' | 'Découverts'

    | 'Fusionnés' | 'Non fusionnés'.
  * Les compteurs des onglets reflètent les totaux par statut,
    et les deux critères (statut + type + domaine + volume +
    recherche texte) s'appliquent simultanément.

### 1.3 Cache incrémental des contacts et archives (Étape 2)
* **Règle validée (Option A)** :
  * L'application mémorise l'empreinte numérique unique (SHA-256)
    de chaque fichier source déjà analysé (carnets, archives
    e-mails, SMS, messageries).
  * Lors du retour à l'Étape 2, aucune archive déjà analysée et
    inchangée n'est relue ; seuls les fichiers nouveaux ou
    modifiés sont traités.
### 1.4 Ouverture non bloquante Étape 1 & Journal local anonymisé
* **Règle validée (Option A — complétée)** :
  * L'ouverture de l'Étape 1 affiche immédiatement les sources
    liées sans analyser leur contenu ni calculer d'empreinte
    sur l'interface ; dès qu'une pièce est listée, l'analyse en
    arrière-plan démarre immédiatement, et le passage à l'étape
    suivante ne bloque jamais la fenêtre.
  * Un journal d'activité local anonymisé enregistre chaque
    opération et erreur éventuelle, consultable depuis
    **Paramètres du dossier** via le bouton **« Ouvrir le journal »**.
---

## 2. Gestion des dossiers & Paramètres

### 2.1 Profils d'anonymisation réutilisables (Export / Import)
* **Règle validée (Option B)** :
  * Un profil exportable/importable (fichier '.json') embarque
    'contacts_manuels.txt', 'mots_exclus_dossier.txt', les
    réglages d'anonymisation/extraction de 'config.ini' (hors
    '.secret_salt') et les décisions 'contacts_decisions.json'
    fusionnées sans écraser l'existant.

### 2.2 Diagnostic de santé au démarrage (OCR & Transcription vocale)
* **Règle validée (Option A)** :
  * Contrôle silencieux en arrière-plan au démarrage ('rapidocr'
    et 'faster-whisper'), état affiché dans **Paramètres du
    dossier** et alerte uniquement lors d'un traitement requis.

### 2.3 Réactivité UI & persistance de navigation entre étapes
* **Règle validée (Option A)** :
  * Chargement contacts, empreintes doublons, Pack Avocat et
    désanonymisation IA en thread secondaire avec notification
    globale ; chaque écran conserve recherche, page et sélection
    tant que le dossier reste ouvert.

### 2.4 Zone unique d'avancement et suivi détaillé par fil
* **Règle validée (Option A — complétée)** :
  * Une **zone d'avancement unique partagée**, située juste sous
    l'en-tête supérieur et au-dessus de l'écran actif (masquée
    au repos), centralise la progression de toutes les étapes
    asynchrones (Étapes 1b, 2, 3, 4, 6, 8, 9 et 10).
  * Elle affiche un titre générique, une barre de progression
    globale pondérée, les slots fixes 'Thread 1' à 'Thread 4'
    (y compris pendant l'anonymisation avec le nom de la pièce
    en cours de masquage), la mention **'Travaux terminés sur
    cette partie'**, puis **'Finalisation...'** et se replie
    intégralement en fin de traitement.

---
## 3. Navigation clavier, Tableaux & Accessibilité

### 3.1 Règle uniforme Double-clic / Entrée / Espace
* **Règle validée (Option A)** :
  * Sur tous les tableaux (Étapes 1, 1b, 2, 3, 4, 7, 9 et 10),
    **double-clic** et 'Entrée' ouvrent l'aperçu (ou l'édition à
    l'Étape 9) ; 'Espace', boutons dédiés et clic droit basculent
    le statut.

### 3.2 Raccourcis de tri rapide & Aide-mémoire 'F1'
* **Règle validée (Mélange A + B)** :
  * 'Ctrl+G' (Garder), 'Ctrl+I' (Ignorer) et 'Ctrl+U' (Remettre
    à trier) s'appliquent en lot uniquement quand le tableau a le
    focus ; 'F1' ouvre la modale d'aide des raccourcis.

### 3.3 Thèmes « Contraste élevé » (Clair et Sombre)
* **Règle validée (Option A + B)** :
  * Menu 'Contraste élevé...' dans la barre latérale proposant
    **Standard**, **Contraste élevé clair** et **Contraste élevé
    sombre**, mémorisé dans '.ui_preferences.json'.

### 3.4 Zoom texte exact, En-tête dégagé & Poignée de menu latéral
* **Règle validée (Options A & B combinées)** :
  * Les contrôles de zoom ('A-', '80 %' à '130 %' par pas de
    '10 %', 'A+', retour exact à '100 %') sont intégrés
    proprement en bas du menu latéral gauche afin de réserver
    100 % de la largeur de l'en-tête au titre et au sous-titre
    de l'étape.
  * La poignée de repli ('◀' / '▶') est placée directement sur
    la bordure verticale séparant le menu latéral de la zone
    principale et reste accessible même lorsque le menu est
    replié.

---

## 4. Découpage, Relance & Réorganisation des lots IA (Étapes 6 & 8)

### 4.1 Gabarits de volume de lot & Relance depuis l'Étape 6
* **Règle validée (Options A & B)** :
  * Gabarits 'Lot léger (~25 000 tokens)', 'Lot standard (~60 000
    tokens)' *(défaut)* et 'Grand contexte (~150 000 tokens)' ; la
    relance repart toujours des textes déjà extraits.

### 4.2 Double plafond (Tokens & Fichiers par dossier) & Bilan Étape 6
* **Règle validée (Option A — complétée)** :
  * Création d'un nouveau dossier 'batch_XX/' dès que le budget
    de tokens **ou** le plafond de fichiers ('1', '5', '10',
    '20', '50', 'Illimité') est atteint ; bilan synthétique et
    avertissement si la taille des pièces fragmente les lots.
### 4.3 Séries de lots & Réorganisation à la volée à l'Étape 8
* **Règle validée (Option A)** :
  * Sélecteur de série ('Lots complets' vs 'Lot ciblé IA #N',
    masqué si unique) et bouton **« Réorganiser les lots... »**
    sans relancer l'anonymisation.

### 4.4 Compactage intelligent des lots IA & Déduplication Pack Avocat
* **Règle validée (Options A partout — strictement périmétrée)** :
  * **Pièces extraites brutes intactes** : les textes bruts et
    pièces originales restent complets pour l'aperçu, le coffre
    et le Pack Avocat.
  * **Identifiants courts dans les lots IA** : chaque pièce est
    désignée par un identifiant court unique ('PIECE_001',
    'PIECE_002'…) sans chemin ni nom de fichier complet, résolu
    automatiquement vers le fichier réel aux Étapes 9 et 10 et
    dans le Pack Avocat.
  * **Règles de compactage des lots IA (Étapes 6 & 10)** :
    1. *Déduplication des historiques de courriels* : texte cité
       remplacé par *« [Historique déjà présent dans le dossier] »*
       **uniquement si le message parent est inclus dans le lot
       ou la sélection en cours**.
    2. *Purge des clauses légales et bannières externes* :
       avertissements de sécurité externe, clauses RGPD et liens
       de désabonnement retirés ou remplacés par *« [Mentions
       légales retirées] »*.
    3. *Condensation des signatures récurrentes* : signature
       complète à la première apparition et à chaque changement
       de fonction/service, puis mention courte ensuite.
    4. *Compactage des espaces et lignes répétitives* : sauts de
       ligne multiples réduits à un seul et lignes consécutives
       identiques regroupées *(ex. « [Ligne répétée N fois] »)*.
    5. *En-têtes condensés & destinataires nominatifs* : en-tête
       sur une ligne unique avec sujet abrégé si fil connu, et
       liste complète des destinataires ('À :' / 'Cc :') sous
       forme **Nom / Prénom** uniquement (sans '(Acoss)' ni
       '<EMAIL_XXX>').
    6. *Condensation des absences, Viva Engage et blocs Teams* :
       absences automatiques sur une ligne, Viva Engage réduit à
       auteur/communauté/titre/extrait, et blocs Teams condensés.
    7. *Plafonnement des listes techniques répétitives* : tout
       bloc de plus de **15 lignes consécutives** de données
       techniques structurées est limité aux **10 premières lignes**.
  * **Pack Avocat Nominatif (Étapes 8 & 10)** : case à cocher
    **« Masquer les historiques de courriels déjà présents dans le
    dossier »** (**cochée par défaut**), évaluée strictement sur
    les pièces retenues dans la sélection.
---

## 5. Étape 7, Étapes 9-10 & Fonctionnalités abandonnées

### 5.1 Étape 7 — Villes, Filtres & Boutons séparés (Options A)
* Action **« C'est une ville »** ('contacts/villes_ajoutees_dossier.txt'),
  filtres uniformes ('À vérifier | Masqués | Ignorés | Tous') et
  boutons séparés **« Ré-anonymiser les lots »** / **« Étape
  suivante -> »** avec alerte anti-oubli.

### 5.2 Étapes 9 & 10 — Correspondance unique & Lots ciblés (Options A)
* Sélection automatique sur identité unique à l'Étape 9 et bouton
  **« Générer un lot IA ciblé »** ('results/cible_ia_01/') à l'Étape 10.

### 5.3 Abandonné — Journal d'audit horodaté des actions utilisateur
* **Statut : Abandonné** ('audits/user_actions.log').
