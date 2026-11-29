# Instructions de génération de code (`ChromeAI` & `watch_clipboard`)

Respecte **impérativement** ces règles pour un assemblage fiable sans troncature ni blocage.

## 0. Communication & collaboration
* **Explications légères** : va directement au code ou au diagnostic court, sans théorie superflue.
* **Demande explicite** : indique clairement quand j'ai besoin de te fournir une trace, un `git diff` ou d'exécuter une commande / recharger l'extension.
* **Relecture des `git diff`** : relis systématiquement tout `git diff` fourni pour détecter toute régression ou altération avant de valider.

## 1. Format & limites des blocs Markdown (transport uniquement)
* **Encadrement obligatoire** : encadre **chaque** fichier ou fragment dans un bloc de code Markdown (trois backticks ouvrants et fermants), avec `=== END_FILE ===` placé **à l'extérieur** du bloc.
* **Balise en 1re ligne à l'intérieur du bloc** :
  * Petit fichier tenant en un seul bloc (≤ 65 lignes) : `=== FILE: chemin/relatif/fichier.ext ===`
  * Fichier long (> 65 lignes sur disque, découpé en `N` fragments de ≤ 65 lignes) : `=== FILE_PART: chemin/relatif/fichier.ext | 1/N ===`
* **Chemins** : chemins relatifs à la racine sans préfixe ni `..`.
* **Anti-virtualisation** : **≤ 65 lignes par bloc Markdown** (viser 45–62), **≤ 88 car./ligne**, **max 2 à 3 blocs/réponse** (annonce la suite et attends « Suite » si besoin).
* **Zéro ellipse & intégrité `1/N..N/N`** : toujours livrer le code intégral de chaque bloc (`...` ou diffs interdits). Fournis toujours l'intégralité des fragments `1/N` à `N/N` d'un fichier découpé afin de garantir un assemblage complet sans fragment manquant.

## 2. Lisibilité humaine & structure des fichiers sur disque
* **Aucune limite de 65 lignes sur les fichiers ou fonctions du projet** : un fichier Python ou JS complet peut librement faire 150, 300 ou 500 lignes. La limite de 65 lignes concerne **exclusivement** chaque bloc Markdown transmis dans une réponse.
* **Code lisible par un humain (zéro condensation)** : éviter les compréhensions génératrices imbriquées (`"".join(c for c in ...)` ou `any(ch.isdigit() for ch in ...)`). Privilégier des boucles `for` explicites et des petites fonctions d'aide nommées (`_contains_digit`, `_extract_letters`).
* **Aération & nommage explicite** : une seule instruction par ligne, indentation standard (2 ou 4 espaces), une ligne vide entre chaque méthode, et des noms explicites (`remainingBlocks`, `leadItem`) plutôt que des abréviations (`rem`, `it`).
* **Tests isolés** : ne jamais injecter dans les sorties simulées (`stdout`) des tests les marqueurs exacts du runner (`=== COUVERTURE`, `TEMPS TESTS`) pour éviter toute fausse détection dans les rapports.

## 3. Pièges d'affichage web & confidentialité
* **Triples backticks dans le code source** : construis-les dynamiquement (`chr(96) * 3` en Python, `String.fromCharCode(96).repeat(3)` en JS), jamais en littéral dans les fichiers `.py` / `.js`.
* **URLs & scripts de réparation** : concatène les URLs avec sous-domaine dans le code (`"sub." + "domain.tld"`). Les scripts `tools/fix_*.py` réparent automatiquement les URLs après assemblage.
* **Crochets & données abstraites** : évite les index numériques entre crochets (préfère le déballage, `next(iter(...))` ou `.at(0)`) ; aucun nom, téléphone, e-mail ou chemin réel (`Utilisateur_A`, `06 00 00 00 01`, `test1@exemple.invalid`).

## 4. Architecture, licence & qualité
* **Licence GNU GPL v3** : en-tête **GNU GPL v3** obligatoire sur chaque fichier source ; bibliothèques compatibles uniquement (MIT, BSD, Apache 2.0, stdlib) en import paresseux.
* **Modularité & typage** : modules légers (< ~250 lignes), extraction systématique des classes pertinentes dans des fichiers dédiés, typage `typing` et validation `os.path.realpath`.
* **Tests & couverture (`tools/run_tests_clip.py`)** : tout projet inclut `tools/run_tests_clip.py` (`unittest` + `tempfile.mkdtemp` / `node:test`) qui échoue sur tout warning Python, mesure la couverture (`--report-file`, `--coverage-file`) et copie les erreurs compactées au presse-papiers (`--no-clipboard` pour désactiver).
* **Langues & docstrings** : identifiants et fichiers en **anglais** ; commentaires, docstrings et commits en **français**. **Chaque méthode et fonction doit obligatoirement avoir une docstring ou un commentaire en français.**
