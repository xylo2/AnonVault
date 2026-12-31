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

---

## 2. Gestion des dossiers & Paramètres

### 2.1 Profils d'anonymisation réutilisables (Export / Import)
* **Règle validée (Option B)** :
  * Un profil exportable/importable (fichier '.json') embarque :
    1. Les règles manuelles ('contacts_manuels.txt').
    2. Les mots exclus du dossier ('mots_exclus_dossier.txt').
    3. Les réglages d'anonymisation et d'extraction de
       'config.ini' (dates de naissance masquées, lieux
       supplémentaires, balises numérotées, options
       NIR/IBAN/adresses/URLs, OCR, diarisation, modèle Whisper)
       — **à l'exclusion** du sel cryptographique '.secret_salt'
       propre à chaque dossier.
    4. Les décisions de tri des contacts
       ('contacts_decisions.json' : contacts *Gardés* et *Mis de
       côté*), fusionnées sans écraser les décisions déjà prises
       dans le dossier cible.
### 2.2 Diagnostic de santé au démarrage (OCR & Transcription vocale)
* **Règle validée (Option A)** :
  * Le contrôle de disponibilité des moteurs hors-ligne ('rapidocr'
    / OCR et 'audio_transcriber' / 'faster-whisper') s'exécute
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

### 2.4 Affichage unifié de l'avancement et parallélisme sur toutes les étapes
* **Règle validée (Option A — complétée)** :
  * Toutes les étapes comportant un traitement lourd (**Étape 1 bis
    Doublons**, **Étape 2 Contacts**, **Étape 3 SMS**, **Étape 4
    Messageries** et **Étape 6 Traitement**) s'exécutent en
    **parallèle sur plusieurs threads** (jusqu'à 4 cœurs) et
    utilisent un **composant d'affichage strictement identique**.
  * L'en-tête affiche uniquement un titre générique d'étape
    (sans nom de fichier mouvant) et une barre de progression
    déterminée reflétant l'avancement **global pondéré** (jamais
    le pourcentage isolé d'un thread).
  * Les emplacements des threads actifs sont affichés dans un
    ordre croissant fixe ('Thread 1' à 'Thread 4'), avec un
    rafraîchissement visuel plafonné à **2 fois par seconde**
    (échantillonnage temporel pour préserver les performances),
    et détaillent également la progression interne des gros
    fichiers en cours de lecture ou d'anonymisation.
  * Lorsqu'un thread termine avant les autres, sa ligne est
    conservée avec la mention **'Travaux terminés sur cette
    partie'**.
  * La phase de **Finalisation** indique l'opération réelle en
    cours (consolidation, calcul d'activité, écriture du cache)
    et le panneau de progression se replie intégralement dès la
    fin du traitement pour ne laisser aucun espace vide.

---

## 3. Navigation clavier, Tableaux & Accessibilité

### 3.1 Règle uniforme Double-clic / Entrée / Espace sur tous les tableaux
* **Règle validée (Option A)** :
  * Sur **tous** les tableaux de l'application (Étapes 1, 1 bis,
    2, 3, 4, 7, 9 et 10), le **double-clic** et la touche
    'Entrée' ouvrent systématiquement la fenêtre d'aperçu
    (ou l'édition de la correspondance à l'Étape 9), tandis que
    la touche 'Espace', les boutons dédiés et le clic droit
    servent à basculer le statut de sélection/tri.
### 3.2 Raccourcis de tri rapide ('Ctrl+G' / 'Ctrl+I' / 'Ctrl+U')
* **Règle validée (Mélange A + B)** :
  * Sur les tableaux de tri (Étapes 2 Contacts, 3 SMS et 4
    Messageries), les combinaisons 'Ctrl+G' (Garder),
    'Ctrl+I' (Ignorer / Mettre de côté) et 'Ctrl+U'
    (Remettre à trier, Étape 2) s'appliquent en lot aux lignes
    sélectionnées **uniquement lorsque le tableau a le focus**.
  * La touche 'F1' ouvre depuis n'importe quel écran une
    modale d'aide-mémoire listant tous les raccourcis clavier.

### 3.3 Thèmes « Contraste élevé » (Clair et Sombre)
* **Règle validée (Option A + B)** :
  * Un bouton 'Contraste élevé...' dans la barre latérale
    ouvre un menu proposant : **Standard**, **Contraste élevé
    clair** ('#FFFFFF' / '#000000') et **Contraste élevé sombre**
    ('#000000' / '#FFFFFF' / '#FACC15'), mémorisé dans
    '.ui_preferences.json'.

### 3.4 Zoom texte exact & Menu latéral rétractable
* **Règle validée (Option A)** :
  * Le zoom texte suit des paliers réguliers ('80 %', '90 %',
    '100 %', '110 %', '120 %', '130 %') permettant de revenir
    exactement à **'100 %'** via 'A-' / 'A+' (en plus du clic
    sur le pourcentage central), et la hauteur de l'en-tête
    s'adapte dynamiquement pour que le titre et le sous-titre
    restent toujours entièrement visibles.
  * Un bouton flèche ('◀' / '▶') permet de replier/déplier le
    menu latéral gauche afin de supprimer tout défilement
    horizontal par défaut sur les tableaux.

---

## 4. Découpage, Relance & Réorganisation des lots IA (Étapes 6 & 8)

### 4.1 Sélecteur de volume de lot & Relance depuis l'Étape 6
* **Règle validée (Options A & B)** :
  * Sur l'écran **Étape 6 — Extraction et traitement** (en
    **Mode IA**), un menu déroulant propose 3 gabarits fixes :
    'Lot léger (~25 000 tokens)', 'Lot standard (~60 000 tokens)'
    *(par défaut)* et 'Grand contexte (~150 000 tokens)'.
  * Lors d'une relance depuis l'Étape 7 ou via « Ré-anonymiser
    uniquement », l'outil repart toujours des textes déjà extraits
    (sans relire les archives ni refaire l'OCR/transcription) et
    reconstruit proprement les lots selon le gabarit actif.

### 4.2 Regroupement par budget de tokens, Fichiers par dossier & Bilan Étape 6
* **Règle validée (Option A — complétée)** :
  * À l'Étape 6 (Mode IA), l'utilisateur règle à la fois la
    **taille maximale d'un lot** (en tokens) et le **nombre
    maximal de fichiers par dossier** ('1', '5', '10', '20',
    '50' ou 'Illimité').
  * Un nouveau dossier 'batch_XX/' est créé dès que **l'un des
    deux plafonds** (volume maximal *ou* nombre maximal de
    fichiers) est atteint.
  * En fin de traitement, un **bilan synthétique** affiche le
    nombre de dossiers générés, la moyenne de fichiers et de
    tokens par dossier ainsi qu'un bouton d'accès direct au
    répertoire des résultats, complété par un **avertissement
    clair** si la taille élevée de certaines pièces a contraint
    à créer des dossiers de moins de fichiers que le plafond
    choisi.
  * Lorsqu'une pièce unique dépasse le budget d'un lot, elle est
    scindée automatiquement en parties numérotées ('_partie_01.txt',
    '_partie_02.txt'...) entre deux messages ou paragraphes.

### 4.3 Séries de lots & Réorganisation à la volée à l'Étape 8
* **Règle validée (Option A)** :
  * Si des lots ciblés (Étape 10) existent, un sélecteur de série
    en haut de l'Étape 8 distingue clairement 'Lots complets
    (Étape 6)' et 'Lot ciblé IA #N (Étape 10)' (activé
    automatiquement après génération), et reste masqué sinon.
  * Un bouton **« Réorganiser les lots... »** permet sur la série
    active de **regrouper** des lots trop fragmentés ou
    d'**exploser** des lots trop volumineux selon un nombre fixe
    de fichiers par dossier ('1', '5', '10', '20'
    ou 'Tout dans 1 seul dossier') sans relancer l'anonymisation.

---

## 5. Étape 7 — Contrôle qualité humain & Enrichissement lexical

### 5.1 Signalement des villes et mots courants par dossier
* **Règle validée (Option A)** :
  * À l'Étape 7, l'action **« C'est une ville »** (bouton et menu
    contextuel) enregistre la commune dans un fichier dédié du
    dossier ('contacts/villes_ajoutees_dossier.txt') et la masque
    immédiatement, tandis que **« Ignorer »** alimente
    'contacts/mots_exclus_dossier.txt'.

### 5.2 Barre de filtres uniforme pour revoir les noms traités
* **Règle validée (Option A)** :
  * Tous les noms détectés restent dans le tableau de l'Étape 7
    avec la même barre de filtres segmentée que les Étapes 2 à 4
    ('Afficher : À vérifier (N) | Masqués (N) | Ignorés (N) |
    Tous (N)') afin de pouvoir revoir et modifier une décision à
    tout moment avant relance.

### 5.3 Boutons de navigation séparés à l'Étape 7 & Alerte anti-oubli
* **Règle validée (Option A)** :
  * L'Étape 7 affiche en permanence **deux boutons distincts** :
    1. **« Ré-anonymiser les lots »** : ramène à l'Étape 6 et
       relance le recalcul de l'anonymisation depuis les textes
       déjà extraits ;
    2. **« Étape suivante -> »** : passe directement à l'étape
       suivante sans relancer l'anonymisation.
  * Si l'utilisateur clique sur **« Étape suivante -> »** alors
    que des décisions de masquage ou d'exclusion ont été modifiées
    depuis la dernière anonymisation, un message d'alerte lui
    propose soit de **relancer l'anonymisation maintenant**, soit
    de **continuer sans recalculer**.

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
    dans un sous-dossier isolé ('results/cible_ia_01/batch_01/'…)
    un nouveau jeu de lots contenant uniquement les pièces citées
    et cochées dans le retour IA, sans mélanger ni écraser les
    lots initiaux.

---

## 7. Fonctionnalités explicitement abandonnées

### 7.1 Journal d'audit horodaté des actions utilisateur
* **Statut : Abandonné** — Ne pas implémenter de journal
  d'historique des actions utilisateur ('audits/user_actions.log').
