# Suivi des tâches — AnonVault

> **Consigne IA obligatoire :**
> 1. **Ordre de criticité** : traiter les tâches par ordre
>    décroissant de criticité (bugs bloquants et cohérence des
>    données d'abord, puis tests et architecture, puis ergonomie).
> 2. **Granularité** : traiter les tâches **lot par lot** tels que
>    regroupés ci-dessous.
> 3. **Validation & Nettoyage** : une tâche n'est considérée comme
>    terminée qu'après **validation complète par les tests
>    unitaires** ('run_tests_clip.py' sans warning ni régression)
>    **et génération/validation du commit Git**. Supprimer toute
>    tâche terminée de ce fichier 'TODO.md'.
> 4. **Arbitrages validés** : consulter
>    'docs/SPECIFICATIONS_FONCTIONNELLES.md' avant toute
>    proposition afin de ne jamais reposer une question tranchée.

## Reste à faire (Prochaines étapes par ordre de criticité)

### Lot 5A — Bugs critiques & Cohérence Étapes 1b, 2, 3, 4 & 6 : Cache SHA-256, Parallélisme & Bandeau unifié
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/email_archive_scanner.py doc_anonymizer/contact_items_cache.py doc_anonymizer/contact_csv_importer.py doc_anonymizer/duplicate_files_manager.py doc_anonymizer/sms_filter_manager.py doc_anonymizer/chat_filter_manager.py doc_anonymizer/disk_cache_base.py doc_anonymizer/gui_loading_banner.py doc_anonymizer/gui_run_page_builder.py doc_anonymizer/gui_async_tasks.py doc_anonymizer/pipeline_extraction_pool.py doc_anonymizer/pipeline_pool_helpers.py'
  - 'export DesktopAppKit -m code -s src/desktop_app_kit/theme.py src/desktop_app_kit/widgets.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.3]** Remplacer le contrôle 'taille + mtime' par une **empreinte SHA-256 par fichier** dans 'EmailArchiveIndexCache' / 'ContactItemsDiskCache' afin de ne jamais relire les archives '.pst' / '.mbox' / '.xml' inchangées lors d'un retour à l'Étape 2.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.4]** Généraliser le parallélisme multi-threads (jusqu'à 4 workers) et le bandeau unifié sur **les 5 étapes lourdes (Doublons 1b, Contacts 2, SMS 3, Messageries 4 et Traitement 6)** :
  - Titre générique stable sans nom de fichier mouvant + barre de progression déterminée affichant le **% global pondéré** (corriger la barre grise indéterminée) ;
  - Slots de threads triés en ordre croissant fixe ('Thread 1' à 'Thread 4'), rafraîchis au maximum 2 fois/seconde (sans perte de performance), incluant l'avancement interne des gros fichiers en extraction et en anonymisation (Étape 6) ;
  - Conserver la ligne d'un thread terminé avec **'Travaux terminés sur cette partie'** tant que les autres tournent ;
  - Détailler l'action réelle pendant la phase **'Finalisation...'** et **replier/masquer intégralement le panneau de progression** une fois terminé (zéro espace vide résiduel).

### Lot 5B — Découpage des lots & Bilan Étape 6 + Navigation Étape 7
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/gui_pages_secondary.py doc_anonymizer/gui_batch_preset_mixin.py doc_anonymizer/workspace_settings_store.py doc_anonymizer/workspace_settings_dialog.py doc_anonymizer/batch_writer.py doc_anonymizer/anonymization_runner.py doc_anonymizer/gui_audit_page.py doc_anonymizer/gui_audit_export_mixin.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.2]** Ajouter à l'Étape 6 le sélecteur **« Fichiers max par dossier »** ('1', '5', '10', '20', '50', 'Illimité') synchronisé avec 'config.ini' ('files_per_folder'), appliquer le double plafond strict (tokens *ou* nombre de fichiers) dans 'AnonymizedBatchWriter', afficher en fin de traitement le **bilan synthétique des lots** (nombre de dossiers, moyenne fichiers/tokens et bouton d'ouverture du dossier) et émettre un **avertissement clair** si la taille des pièces a fragmenté les dossiers en deçà du nombre de fichiers demandé.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §5.1]** Séparer à l'Étape 7 les deux boutons permanents **« Ré-anonymiser les lots »** (retour Étape 6 + recalcul) et **« Étape suivante -> »** (passage direct), avec **alerte de confirmation** si des décisions ont été modifiées sans avoir été ré-anonymisées.
### Lot 5C — Ergonomie critique : Zoom 100 % exact, En-tête adaptatif & Menu latéral rétractable
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/gui_shell_builder.py doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_window_lifecycle.py'
  - 'export DesktopAppKit -m code -s src/desktop_app_kit/theme.py src/desktop_app_kit/scroll_area.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §3.4]** Calibrer les paliers de zoom ('80 %' -> '130 %' par pas de '10 %') pour retomber exactement sur '100 %', et rendre la hauteur de l'en-tête adaptative au zoom pour que le titre ne disparaisse plus à '100 %+' ni ne soit tronqué à '85 %'.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §3.4]** Ajouter un bouton flèche ('◀' / '▶') permettant de replier/déplier le menu latéral gauche et ajuster les largeurs de colonnes pour supprimer le défilement horizontal par défaut.

### Lot 5 ter — Pertinence des tests (passe 2) : Cache SHA-256, Multi-threads, Reprise pipeline & Audit -> Dé-anonymisation
* **Commande d'export :**
  'export AnonVault -s TODO.md tests/test_critical_edge_cases_lot5.py tests/test_linked_and_duplicates.py tests/test_gui_runner_and_tables_edges.py tests/test_gui_mixins_workflows_coverage.py tests/test_coverage_core_boost.py tests/test_coverage_gui_boost.py doc_anonymizer/pipeline_runner.py doc_anonymizer/audit_review_service.py doc_anonymizer/deanonymizer.py doc_anonymizer/email_archive_scanner.py doc_anonymizer/sms_filter_manager.py doc_anonymizer/gui_loading_banner.py'
- [ ] **Ajouter les 5 scénarios critiques manquants (dans 'tests/test_critical_edge_cases_lot5.py')** :
  1. Invalidation du cache SHA-256 ('EmailArchiveIndexCache' / 'ContactItemsDiskCache') lorsqu'une archive est modifiée **à taille d'octets identique** ;
  2. Exécution parallèle multi-threads ('SmsFilterManager' & 'EmailArchiveIndexCache.inspect_many_cached') vérifiant l'ordre fixe 'Thread 1..4', la mention 'Travaux terminés sur cette partie' et le repli final du bandeau ('gui_loading_banner.py') ;
  3. Interruption ('stop_event.set()') en cours d'exécution Étape 6 puis reprise sans perte ni doublon dans 'results/batch_*' ;
  4. Changement d'utilisateur principal ('main_character') entre deux passes et vérification de la mise à jour des en-têtes et règles ;
  5. Décision prise à l'Étape 7 ('approve_audit_mask' / 'exclude_audit_false_positive') exploitée directement par 'DocumentDeanonymizer' à l'Étape 10.
- [ ] **Alléger les assertions fragiles et mocks de pure couverture** : découpler 'test_linked_and_duplicates.py' du comptage interne d'appels 'compute_sha256', et dans 'test_gui_runner_and_tables_edges.py', 'test_gui_mixins_workflows_coverage.py', 'test_coverage_core_boost.py' et 'test_coverage_gui_boost.py', remplacer les 'MagicMock' de contrôleur/pipeline par des exécutions sur répertoire temporaire vérifiant les fichiers produits sur disque.

### Lot 6 — Étapes 1 & 2 : Période utile dès le dépôt, Filtres cumulatifs & Domaines
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/gui_pages.py doc_anonymizer/gui_gate_documents_pages.py doc_anonymizer/gui_pages_filters.py doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_contact_table_helpers.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/workspace_settings_store.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.0]** Afficher dès l'Étape 1 (Dépôt des pièces) le sélecteur rapide **« Période utile du dossier : Du ... au ... »** synchronisé avec 'config.ini' ('date_from' / 'date_to') pour ignorer d'emblée les historiques hors période avant le tri.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut ('Tous' / 'À trier' / 'Gardés' / 'Mis de côté') et le filtre de type ('Tous types' / 'Carnets initiaux' / 'Découverts' / 'Fusionnés' / 'Non fusionnés') à l'Étape 2.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.1]** Implémenter le regroupement du filtre par domaine des contacts ('Sans domaine (N)', top 15 des domaines ≥ 2 contacts, 'Autres domaines (N)') et ajouter au menu contextuel (clic droit) les actions groupées **« Garder / Écarter tout le domaine @... (N) »**.
### Lot 7 — Profils d'anonymisation & Diagnostic santé démarrage
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md gui_anonymizer.py doc_anonymizer/workspace_settings_dialog.py doc_anonymizer/workspace_manager.py doc_anonymizer/config_manager.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/comm_extractors.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.1]** Implémenter l'export/import de « Profils d'anonymisation » réutilisables ('contacts_manuels.txt' + 'mots_exclus_dossier.txt' + réglages INI + 'contacts_decisions.json').
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.2]** Ajouter un diagnostic de santé silencieux au démarrage (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers temporaires orphelins ('.tmp_shared_*.txt').

### Lot 8 — Ergonomie UI : Tokens, Barre latérale, Tri & Zoom
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/gui_tables_mixin.py'
- [ ] Cocher '✓' les étapes complétées dans la barre latérale, persister le tri des tableaux dans '.ui_preferences.json', adapter le libellé en Mode Avocat et rendre le 'wraplength' dynamique au zoom.

### Lot 8 bis (ITÉRATION IA) — Lots ciblés Étape 10 & Réorganisation Étape 8
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_lawyer_pack_mixin.py doc_anonymizer/batch_splitter.py doc_anonymizer/batch_writer.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §5.2]** Ajouter à l'Étape 10 le bouton **« Générer un lot IA ciblé »** créant un sous-dossier isolé ('results/cible_ia_01/batch_01/'…) à partir des pièces cochées dans le retour IA.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.3]** Ajouter à l'Étape 8 le sélecteur de série ('Lots complets (Étape 6)' vs 'Lot ciblé IA #N (Étape 10)', masqué si une seule série existe) et l'outil **« Réorganiser les lots... »** pour regrouper ou exploser les lots selon un nombre fixe de fichiers ('1', '5', '10', '20' ou '1 seul dossier').

### Lot 8 ter — Compactage intelligent des lots IA, Identifiants courts & Déduplication dans le Pack Avocat
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/anonymization_runner.py doc_anonymizer/batch_splitter.py doc_anonymizer/batch_writer.py doc_anonymizer/text_utils.py doc_anonymizer/deanonymizer.py doc_anonymizer/dossier_exporter.py doc_anonymizer/dossier_piece_collector.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_lawyer_pack_mixin.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.4]** Attribuer à chaque pièce des lots IA un **identifiant court unique** ('PIECE_001', 'PIECE_002'…) avec table de correspondance interne résolue automatiquement vers le fichier réel aux Étapes 9 et 10 et lors de la génération du Pack Avocat.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.4]** Implémenter le compactage lors de la génération des lots IA : déduplication des historiques de courriels présents dans le périmètre du lot, purge des clauses légales et bannières externes, condensation des signatures récurrentes après première apparition ou changement de poste, en-têtes condensés sur une ligne avec destinataires nominatifs (Nom/Prénom uniquement), condensation Viva Engage / sondages / absences automatiques, condensation des encarts de visioconférence, plafonnement à 10 lignes des listes techniques répétitives > 15 lignes, et compression des lignes vides/répétitives.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.4]** Ajouter la case à cocher **« Masquer les historiques de courriels déjà présents dans le dossier »** (cochée par défaut) à la génération du Pack Avocat Nominatif (Étape 8 et Étape 10), évaluée strictement sur le sous-ensemble de pièces effectivement retenues dans le pack.

### Lot 9 — Accessibilité : Contraste élevé, Lecteur d'écran & Clavier
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_pages.py doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_dialogs.py'
  - 'export DesktopAppKit -m code -s src/desktop_app_kit/theme.py src/desktop_app_kit/widgets.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §3.2 & §3.3]** Ajouter les thèmes « Contraste élevé » (Clair & Sombre au choix), renforcer les annonces d'état en mode lecteur d'écran ('SCREEN_READER_MODE'), et compléter la navigation clavier ('Ctrl+G' / 'Ctrl+I' / 'Ctrl+U' uniquement avec focus tableau, 'Échap' contextuel + fermeture des modales, 'Gauche'/'Droite' sur 'CleanSegmentedTabs', focus 'Tab' visible, aide-mémoire 'F1').

### Lot 9 bis — Étape 7 : Signalement des villes par dossier
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md doc_anonymizer/audit_review_service.py doc_anonymizer/gui_audit_page.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/workspace_ini_builder.py doc_anonymizer/config_paths_helper.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §5.1]** Ajouter à l'Étape 7 l'action **« C'est une ville »** enregistrant la commune dans 'contacts/villes_ajoutees_dossier.txt' (en complément de 'contacts/mots_exclus_dossier.txt' pour « Ignorer ») afin de masquer la ville dans le dossier et de conserver des fichiers propres prêts à être relus pour enrichir le dictionnaire officiel.

### Lot 10 — Documentation : Badges CI dans 'README.md'
* **Commande d'export :**
  'export AnonVault -m skeleton -s README.md'
- [ ] Ajouter dans 'README.md' les badges d'état CI (GitHub Actions) des projets frères ('DesktopAppKit', 'DocumentExtractor', 'ContactsNormalizer', 'TextAnonymizer', 'AudioTranscriber', 'TestsRunner').
