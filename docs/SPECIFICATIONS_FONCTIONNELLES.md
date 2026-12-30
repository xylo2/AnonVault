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

### 2.4 Affichage unifié de l'avancement sur toutes les étapes
* **Règle validée (Option A)** :
  * Toutes les étapes comportant un traitement long (Étapes 1, 2,
    3, 4 et 6) utilisent un composant et un format d'affichage
    identiques : une barre de progression **globalement croissante**
    (pondérée sur l'ensemble des fichiers à traiter, sans jamais
    reculer) accompagnée d'un emplacement fixe par fichier actif
    en parallèle (1 par thread) affichant son compteur individuel
    sans clignotement ni écrasement.

---

## 3. Navigation clavier, Tableaux & Accessibilité

### 3.1 Règle uniforme Double-clic / Entrée / Espace sur tous les tableaux
* **Règle validée (Option A)** :
  * Sur **tous** les tableaux de l'application (Étapes 1, 1 bis,
    2, 3, 4, 7, 9 et 10), le **double-clic** et la touche
    **`Entrée`** ouvrent systématiquement la fenêtre d'aperçu
    (ou l'édition de la correspondance à l'Étape 9), tandis que
    la touche **`Espace`**, les boutons dédiés et le clic droit
    servent à basculer le statut de sélection/tri.
### 3.2 Raccourcis de tri rapide (`Ctrl+G` / `Ctrl+I` / `Ctrl+U`)
* **Règle validée (Mélange A + B)** :
  * Sur les tableaux de tri (Étapes 2 Contacts, 3 SMS et 4
    Messageries), les combinaisons **`Ctrl+G`** (Garder),
    **`Ctrl+I`** (Ignorer / Mettre de côté) et **`Ctrl+U`**
    (Remettre à trier, Étape 2) s'appliquent en lot aux lignes
    sélectionnées **uniquement lorsque le tableau a le focus**.
  * La touche **`F1`** ouvre depuis n'importe quel écran une
    modale d'aide-mémoire listant tous les raccourcis clavier.

### 3.3 Thèmes « Contraste élevé » (Clair et Sombre)
* **Règle validée (Option A + B)** :
  * Un bouton **`Contraste élevé...`** dans la barre latérale
    ouvre un menu proposant : **Standard**, **Contraste élevé
    clair** (`#FFFFFF` / `#000000`) et **Contraste élevé sombre**
    (`#000000` / `#FFFFFF` / `#FACC15`), mémorisé dans
    `.ui_preferences.json`.

---

## 4. Découpage, Relance & Réorganisation des lots IA (Étapes 6 & 8)

### 4.1 Sélecteur de volume de lot & Relance depuis l'Étape 6
* **Règle validée (Options A & B)** :
  * Sur l'écran **Étape 6 — Extraction et traitement** (en
    **Mode IA**), un menu déroulant propose 3 gabarits fixes :
    **`Lot léger (~25 000 tokens)`**, **`Lot standard (~60 000 tokens)`**
    *(par défaut)* et **`Grand contexte (~150 000 tokens)`**.
  * Lors d'une relance depuis l'Étape 7 ou via « Ré-anonymiser
    uniquement », l'outil repart toujours des textes déjà extraits
    (sans relire les archives ni refaire l'OCR/transcription) et
    reconstruit proprement les lots selon le gabarit actif.

### 4.2 Regroupement par budget de tokens & Scission propre
* **Règle validée (Option A)** :
  * Chaque répertoire `batch_XX/` cumule des fichiers anonymisés
    jusqu'à atteindre le budget global en tokens sélectionné (sans
    créer un dossier par fichier lorsqu'ils peuvent être regroupés),
    puis bascule sur le répertoire suivant.
  * Lorsqu'une pièce unique dépasse le budget d'un lot, elle est
    scindée automatiquement en parties numérotées (`_partie_01.txt`,
    `_partie_02.txt`...) entre deux messages ou paragraphes.
### 4.3 Séries de lots & Réorganisation à la volée à l'Étape 8
* **Règle validée (Option A)** :
  * Si des lots ciblés (Étape 10) existent, un sélecteur de série
    en haut de l'Étape 8 distingue clairement **`Lots complets
    (Étape 6)`** et **`Lot ciblé IA #N (Étape 10)`** (activé
    automatiquement après génération), et reste masqué sinon.
  * Un bouton **« Réorganiser les lots... »** permet sur la série
    active de **regrouper** des lots trop fragmentés ou
    d'**exploser** des lots trop volumineux selon un nombre fixe
    de fichiers par dossier (**`1`**, **`5`**, **`10`**, **`20`**
    ou **`Tout dans 1 seul dossier`**) sans relancer l'anonymisation.

---

## 5. Étape 7 — Contrôle qualité humain & Enrichissement lexical

### 5.1 Signalement des villes et mots courants par dossier
* **Règle validée (Option A)** :
  * À l'Étape 7, l'action **« C'est une ville »** (bouton et menu
    contextuel) enregistre la commune dans un fichier dédié du
    dossier (`contacts/villes_ajoutees_dossier.txt`) et la masque
    immédiatement, tandis que **« Ignorer »** alimente
    `contacts/mots_exclus_dossier.txt`.

### 5.2 Barre de filtres uniforme pour revoir les noms traités
* **Règle validée (Option A)** :
  * Tous les noms détectés restent dans le tableau de l'Étape 7
    avec la même barre de filtres segmentée que les Étapes 2 à 4
    (`Afficher : À vérifier (N) | Masqués (N) | Ignorés (N) |
    Tous (N)`) afin de pouvoir revoir et modifier une décision à
    tout moment avant relance.

---

## 6. Étapes 9 & 10 — Désanonymisation & Boucle itérative IA

### 6.1 Correspondance unique automatique à l'Étape 9
* **Règle validée (Option A)** :
  * Lorsqu'un alias ou jeton correspond à une seule identité
    connue dans le dossier, l'outil sélectionne automatiquement
    cette identité unique sans proposer d'homonymes théoriques ;
    la liste déroulante n'est affichée qu'en cas d'ambiguïté réelle.

### 6.2 Génération de lots ciblés depuis l'Étape 10
* **Règle validée (Option A)** :
  * À l'Étape 10, un bouton **« Générer un lot IA ciblé »** crée
    dans un sous-dossier isolé (`results/cible_ia_01/batch_01/`…)
    un nouveau jeu de lots contenant uniquement les pièces citées
    et cochées dans le retour IA, sans mélanger ni écraser les
    lots initiaux.

---

## 7. Fonctionnalités explicitement abandonnées

### 7.1 Journal d'audit horodaté des actions utilisateur
* **Statut : Abandonné** — Ne pas implémenter de journal
  d'historique des actions utilisateur (`audits/user_actions.log`).
