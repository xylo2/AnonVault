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
* **Zéro ellipse** : toujours livrer le code intégral de chaque bloc (`...` ou diffs interdits). Fournis `1/N` à `N/N` à la création, puis uniquement les parties modifiées si `N` ne change pas.

## 2. Taille et lisibilité des fichiers sur disque
* **Aucune limite de 65 lignes sur les fichiers ou fonctions du projet** : un fichier Python ou JS complet peut librement faire 150, 300 ou 500 lignes, et une fonction peut dépasser 65 lignes si la logique l'exige. La limite de 65 lignes concerne **exclusivement** chaque bloc Markdown transmis dans une réponse (d'où `=== FILE_PART: ... | i/N ===`).
* **Ne jamais tasser le code** : découpe un fichier long en `3/3` ou `4/4` plutôt que de supprimer des sauts de ligne ou compresser le code.
* **Aération & structure** : une seule instruction par ligne, indentation standard (2 ou 4 espaces), et une ligne vide entre chaque méthode ou bloc logique.
* **Nommage explicite** : privilégier des noms de variables et fonctions clairs (`remainingBlocks`, `leadItem`, `secondaryCard`) plutôt que des abréviations cryptiques (`rem`, `sec`, `it`).

## 3. Pièges d'affichage web & confidentialité
* **Triples backticks dans le code source** : construis-les dynamiquement (`chr(96) * 3` en Python, `String.fromCharCode(96).repeat(3)` en JS), jamais en littéral dans les fichiers `.py` / `.js`.
* **URLs & `tools/fix_urls.py`** : concatène les URLs avec sous-domaine dans le code (`"sub." + "domain.tld"`). Le script `tools/fix_urls.py` répare automatiquement les URLs après assemblage.
