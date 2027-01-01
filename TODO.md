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

### Lot 5 bis — Ergonomie UI globale, Zone unique d'avancement & Navigation non bloquante Étape 1
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/gui_shell_builder.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_loading_banner.py doc_anonymizer/gui_async_tasks.py doc_anonymizer/gui_step1_prewarm_mixin.py doc_anonymizer/gui_ingest_mixin.py doc_anonymizer/gui_gate_mixin.py doc_anonymizer/gui_run_page_builder.py doc_anonymizer/anonymization_runner.py doc_anonymizer/pipeline_pool_helpers.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §3.4]** Déplacer les contrôles de zoom ('A-', '100 %', 'A+') en bas du menu latéral gauche (juste au-dessus de *Guide d'export...*) pour libérer 100 % de la largeur de l'en-tête au titre et au sous-titre, et placer la poignée de repli ('◀' / '▶') sur la bordure verticale séparant le menu latéral de la zone principale.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.4]** Créer une zone d'avancement unique partagée située sous l'en-tête supérieur et au-dessus de l'écran actif (masquée au repos, affichée automatiquement pendant les traitements) remplaçant les bandeaux dispersés, et afficher le détail en direct par fil ('Thread 1' à 'Thread 4' avec le nom de la pièce en cours) pendant l'anonymisation.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.4]** Démarrer immédiatement la pré-analyse en arrière-plan dès qu'une pièce est listée à l'Étape 1 (sans attendre le clic sur « Étape suivante ») et garantir une navigation instantanée sans gel de la fenêtre (y compris sur partage réseau).

### Lot 5 ter — Pertinence des tests (passe 2) : Cas limites critiques, Étape 10 PIECE_XXX & Réduction des mocks
* **Commande d'export :**
  'export AnonVault -s TODO.md tests/test_critical_edge_cases_lot5.py tests/test_lot8ter_compactor_and_pieces.py tests/test_linked_and_duplicates.py tests/test_gui_runner_and_tables_edges.py tests/test_gui_mixins_workflows_coverage.py tests/test_coverage_core_boost.py tests/test_coverage_gui_boost.py doc_anonymizer/pipeline_runner.py doc_anonymizer/audit_review_service.py doc_anonymizer/deanonymizer.py doc_anonymizer/deanon_sources_loader.py doc_anonymizer/email_archive_scanner.py doc_anonymizer/sms_filter_manager.py doc_anonymizer/gui_loading_banner.py'
- [ ] **Ajouter les 6 scénarios critiques manquants (dans 'tests/test_critical_edge_cases_lot5.py' et 'tests/test_lot8ter_compactor_and_pieces.py')** :
  1. Invalidation du cache SHA-256 ('EmailArchiveIndexCache' / 'ContactItemsDiskCache') lorsqu'une archive est modifiée **à taille d'octets identique** ;
  2. Exécution parallèle multi-threads ('SmsFilterManager' & 'EmailArchiveIndexCache.inspect_many_cached') vérifiant l'ordre fixe 'Thread 1..4', la mention 'Travaux terminés sur cette partie' et le repli final du bandeau ('gui_loading_banner.py') ;
  3. Interruption ('stop_event.set()') en cours d'exécution Étape 6 puis reprise sans perte ni doublon dans 'results/batch_*' ;
  4. Changement d'utilisateur principal ('main_character') entre deux passes et vérification de la mise à jour des en-têtes et règles ;
  5. Décision prise à l'Étape 7 ('approve_audit_mask' / 'exclude_audit_false_positive') exploitée directement par 'DocumentDeanonymizer' à l'Étape 10 ;
  6. Restitution complète à l'Étape 10 ('DocumentDeanonymizer') d'un compte-rendu IA citant 'PIECE_001' / 'PIECE_002' et générant le dossier complet nominatif ('Dossier_Complet_Nominatif.zip').
- [ ] **Alléger les assertions fragiles et mocks de pure couverture** : découpler 'test_linked_and_duplicates.py' du comptage interne d'appels 'compute_sha256', et dans 'test_gui_runner_and_tables_edges.py', 'test_gui_mixins_workflows_coverage.py', 'test_coverage_core_boost.py' et 'test_coverage_gui_boost.py', remplacer les 'MagicMock' de contrôleur/pipeline par des exécutions sur répertoire temporaire vérifiant les fichiers produits sur disque.
- [ ] **Finaliser les tests du journal local anonymisé (dans 'tests/test_activity_logger_and_step1_nonblocking.py')** :
  1. Remplacer l'accès direct à l'attribut privé '_MAX_BYTES' lors du test de rotation par un paramètre explicite ou une méthode dédiée sur 'AppActivityLogger' ;
  2. Vérifier en test d'intégration que l'enregistrement des paramètres du dossier ('_on_workspace_settings_saved') écrit bien une entrée horodatée dans 'audits/anonvault_activity.log'.
### Lot 6 — Étapes 1 & 2 : Période utile dès le dépôt, Filtres cumulatifs & Domaines
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md docs/SPECIFICATIONS_FONCTIONNELLES.md doc_anonymizer/gui_pages.py doc_anonymizer/gui_gate_documents_pages.py doc_anonymizer/gui_pages_filters.py doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_contact_table_helpers.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/workspace_settings_store.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.0]** Afficher dès l'Étape 1 (Dépôt des pièces) le sélecteur rapide **« Période utile du dossier : Du ... au ... »** synchronisé avec 'config.ini' ('date_from' / 'date_to') pour ignorer d'emblée les historiques hors période avant le tri.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut ('Tous' / 'À trier' / 'Gardés' / 'Mis de côté') et le filtre de type ('Tous types' / 'Carnets initiaux' / 'Découverts' / 'Fusionnés' / 'Non fusionnés') à l'Étape 2.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.1]** Implémenter le regroupement du filtre par domaine des contacts ('Sans domaine (N)', top 15 des domaines ≥ 2 contacts, 'Autres domaines (N)') et ajouter au menu contextuel (clic droit) les actions groupées **« Garder / Écarter tout le domaine @... (N) »**.

### Lot 7 — Profils d'anonymisation & Diagnostic santé démarrage
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md gui_anonymizer.py doc_anonymizer/workspace_settings_dialog.py doc_anonymizer/workspace_manager.py doc_anonymizer/config_manager.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/comm_extractors.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.1]** Implémenter l'export/import de « Profils d'anonymisation » réutilisables ('contacts_manuels.txt' + 'mots_exclus_dossier.txt' + réglages INI + 'contacts_decisions.json').
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §2.2]** Ajouter un diagnostic de santé silencieux au démarrage (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers temporaires orphelins ('.tmp_shared_*.txt').

### Lot 8 — Ergonomie UI : Tokens, Barre latérale, Tri & Zoom
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/gui_tables_mixin.py'
- [ ] Cocher '✓' les étapes complétées dans la barre latérale, persister le tri des tableaux dans '.ui_preferences.json', adapter le libellé en Mode Avocat et rendre le 'wraplength' dynamique au zoom.

### Lot 8 bis (ITÉRATION IA) — Lots ciblés Étape 10 & Réorganisation Étape 8
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_lawyer_pack_mixin.py doc_anonymizer/batch_splitter.py doc_anonymizer/batch_writer.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §5.2]** Ajouter à l'Étape 10 le bouton **« Générer un lot IA ciblé »** créant un sous-dossier isolé ('results/cible_ia_01/batch_01/'…) à partir des pièces cochées dans le retour IA.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.3]** Ajouter à l'Étape 8 le sélecteur de série ('Lots complets (Étape 6)' vs 'Lot ciblé IA #N (Étape 10)', masqué si une seule série existe) et l'outil **« Réorganiser les lots... »** pour regrouper ou exploser les lots selon un nombre fixe de fichiers ('1', '5', '10', '20' ou '1 seul dossier').

### Lot 9 — Accessibilité : Contraste élevé, Lecteur d'écran & Clavier
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_pages.py doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_dialogs.py
export DesktopAppKit -m code -s src/desktop_app_kit/theme.py src/desktop_app_kit/widgets.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §3.2 & §3.3]** Ajouter les thèmes « Contraste élevé » (Clair & Sombre au choix), renforcer les annonces d'état en mode lecteur d'écran ('SCREEN_READER_MODE'), et compléter la navigation clavier ('Ctrl+G' / 'Ctrl+I' / 'Ctrl+U' uniquement avec focus tableau, 'Échap' contextuel + fermeture des modales, 'Gauche'/'Droite' sur 'CleanSegmentedTabs', focus 'Tab' visible, aide-mémoire 'F1').

### Lot 9 bis — Étape 7 : Signalement des villes par dossier
* **Commandes d'export :**
  - 'export AnonVault -m code -s TODO.md doc_anonymizer/audit_review_service.py doc_anonymizer/gui_audit_page.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/workspace_ini_builder.py doc_anonymizer/config_paths_helper.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §5.1]** Ajouter à l'Étape 7 l'action **« C'est une ville »** enregistrant la commune dans 'contacts/villes_ajoutees_dossier.txt' (en complément de 'contacts/mots_exclus_dossier.txt' pour « Ignorer ») afin de masquer la ville dans le dossier et de conserver des fichiers propres prêts à être relus pour enrichir le dictionnaire officiel.

### Lot 10 — Documentation : Badges CI dans 'README.md'
* **Commandes d'export :**
  - 'export AnonVault -m skeleton -s README.md'
- [ ] Ajouter dans 'README.md' les badges d'état CI (GitHub Actions) des projets frères ('DesktopAppKit', 'DocumentExtractor', 'ContactsNormalizer', 'TextAnonymizer', 'AudioTranscriber', 'TestsRunner').
