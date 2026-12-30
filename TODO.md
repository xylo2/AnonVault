# Suivi des tâches — AnonVault

> **Consigne IA obligatoire :**
> 1. **Ordre de criticité** : traiter les tâches par ordre
>    décroissant de criticité (bugs bloquants et cohérence des
>    données d'abord, puis tests et architecture, puis ergonomie).
> 2. **Granularité** : traiter les tâches **lot par lot** tels que
>    regroupés ci-dessous.
> 3. **Validation & Nettoyage** : une tâche n'est considérée comme
>    terminée qu'après **validation complète par les tests
>    unitaires** (`run_tests_clip.py` sans warning ni régression)
>    **et génération/validation du commit Git**. Supprimer toute
>    tâche terminée de ce fichier `TODO.md`.
> 4. **Arbitrages validés** : consulter
>    `docs/SPECIFICATIONS_FONCTIONNELLES.md` avant toute
>    proposition afin de ne jamais reposer une question tranchée.

## Reste à faire (Prochaines étapes par ordre de criticité)

### Lot 1 (BLOQUANT CI) — Déblocage du CI Linux (deadlock Xvfb / Tkinter)
* **Commandes d'export :**
  - `export DesktopAppKit -m code -s src/desktop_app_kit/scroll_area.py src/desktop_app_kit/widgets.py`
  - `export AnonVault -s TODO.md tests/gui_test_helpers.py tests/test_step6_progress_ui.py tests/test_app_full_navigation.py tests/test_contact_merge_and_split.py tests/test_coverage_gui_boost.py tests/test_coverage_gui_flows.py tests/test_ctk_widgets_and_tables_coverage.py tests/test_dialogs_and_runner_ui_coverage.py tests/test_duplicate_files.py tests/test_gui_ergonomics.py tests/test_screen_reader_and_tools_coverage.py`
* **Diagnostic vérifié :**
  1. Le job `Tests Ubuntu & Windows` bloque sous Ubuntu/Xvfb après le test 82 sur 219 avec `invalid command name "..._sync_scroll_region"` puis timeout `faulthandler` dans `tkinter/__init__.py` (`getint_event`), entraînant `0/0 tests KO` et `0.0% < 85.0%`.
  2. **Cause 1 (`AnonVault`)** : `tests/gui_test_helpers.py` garde une racine Tcl/Tk unique `_SHARED_APP` jusqu'à `atexit`, tandis que les 10 fichiers de tests listés ci-dessus instancient et détruisent une 2e racine `tk.Tk()` / `AnonymizerGuiApp()` indépendante en parallèle, provoquant un deadlock X11 sur `<Configure>` lors de `destroy()`.
  3. **Cause 2 (`DesktopAppKit`)** : dans `src/desktop_app_kit/scroll_area.py`, `ScrollablePageContainer._schedule_sync()` planifie `_sync_scroll_region` via `after_idle` sans l'annuler sur `<Destroy>` et sans attraper `tk.TclError` si le widget est détruit entre-temps.
* **Procédure de validation locale sous WSL2 (Ubuntu) depuis Windows 11 :**
  1. Installer une fois sous WSL2 (`wsl -d Ubuntu`) : `sudo apt-get update && sudo apt-get install -y python3-venv python3-tk xvfb`
  2. Créer un venv Linux séparé de `.venv` Windows : `cd /mnt/c/git/AnonVault && python3 -m venv .venv-wsl && .venv-wsl/bin/pip install -U pip && grep -v '^faster-whisper' requirements.txt > /tmp/req_wsl.txt && .venv-wsl/bin/pip install -r /tmp/req_wsl.txt`
  3. Exécuter la commande CI exacte sans commiter sur GitHub : `xvfb-run -a .venv-wsl/bin/python -X dev tools/run_tests_clip.py --no-clipboard --skip-audit --min-coverage 85`
  4. Isolation rapide d'un blocage GUI : `xvfb-run -a .venv-wsl/bin/python -X dev -m unittest tests/test_contact_items_cache.py tests/test_step6_progress_ui.py`
- [ ] Corriger `ScrollablePageContainer` dans `DesktopAppKit` (`src/desktop_app_kit/scroll_area.py`) pour annuler `_sync_after_id` sur `<Destroy>` et ignorer `tk.TclError` dans `_sync_scroll_region`.
- [ ] Migrer les 10 tests GUI d'`AnonVault` listés ci-dessus vers `acquire_shared_gui_app` / `release_shared_gui_app` (zéro création directe de `tk.Tk()` ou `AnonymizerGuiApp()`), puis valider sous WSL2 et GitHub Actions.
### Lot 1 bis (CRITIQUE) — Correctifs bloquants Étapes 2, 6 et 8
* **Commandes d'export :**
  - `export AnonVault -m code -s TODO.md doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/batch_writer.py doc_anonymizer/pipeline_runner.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/contact_items_cache.py doc_anonymizer/gui_export_page_mixin.py`
  - `export DesktopAppKit -m code -s src/desktop_app_kit/dropdown.py`
  - `export ContactsNormalizer -m code -s src/contact_normalizer/contact_grouping_service.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §4.1 & §4.2]** Corriger la relance Étape 7 -> 6 (`reset_anonymize_only` depuis les textes extraits) et le découpage des lots (`batch_writer.py`) pour regrouper les pièces jusqu'au budget de tokens au lieu de générer 1 dossier par fichier.
- [ ] Optimiser la défusion d'un contact à l'Étape 2 (`split_contact_item` + invalidation ciblée du cache) afin d'éviter le gel CPU sur un carnet de 2 400+ contacts.
- [ ] Corriger la fermeture intempestive des menus déroulants (`CleanDropdown` dans `DesktopAppKit`, notamment le sélecteur de lot à l'Étape 8).

### Lot 2 — Cohérence des données : Source unique de sélection des contacts
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/contact_csv_importer.py doc_anonymizer/contact_discovery_loader.py doc_anonymizer/contact_catalog_sync_helper.py doc_anonymizer/extraction_helpers.py`
- [ ] Unifier la persistance des sélections de contacts entre `contacts_decisions.json`, `whitelist_contacts.json` et `selected_extraction_contacts.txt` autour d'une source de vérité unique afin d'éliminer tout risque de désynchronisation entre l'Étape 2 (UI) et l'Étape 6 (extraction) et garantir la fluidité sur 2 400+ contacts / 7 500+ e-mails.

### Lot 2 bis (UX & SUIVI) — Progression unifiée & Harmonie des tableaux
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/email_archive_scanner.py doc_anonymizer/gui_loading_banner.py doc_anonymizer/gui_runner_progress_mixin.py doc_anonymizer/gui_contact_setup_page.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/gui_duplicates_page.py doc_anonymizer/gui_sms_filter_page.py doc_anonymizer/gui_deanon_page_mixin.py doc_anonymizer/gui_dossier_builder_page.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §2.4]** Déployer un composant d'avancement identique sur toutes les étapes longues (Étapes 1, 2, 3, 4 et 6) : barre de progression globale croissante (sans jamais reculer) + 1 emplacement fixe par fichier actif en parallèle (1 par thread) sans clignotement.
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §3.1]** Généraliser la règle **Double-clic / Entrée = Aperçu (ou édition à l'Étape 9)** et **Espace = Basculer le statut** à tous les tableaux (Étapes 1, 1 bis, 2 avec nouvelle modale d'aperçu contact/source, 3, 4, 7, 9 et 10).

### Lot 3 — Architecture : Suppression des rustines et façades transitoires (Option A)
* **Commandes d'export :**
  - `export AnonVault -m code -s TODO.md tools/check_code_rules.py tools/fix_docs_and_svg_urls.py tools/run_tests_clip.py doc_anonymizer/gui_widgets.py doc_anonymizer/gui_dropdown.py doc_anonymizer/gui_startup_error.py doc_anonymizer/power_manager.py doc_anonymizer/deanon_vault.py doc_anonymizer/contact_grouping_service.py doc_anonymizer/sibling_bootstrap.py`
  - `export DesktopAppKit -m code -s src/desktop_app_kit/__init__.py src/desktop_app_kit/widgets.py src/desktop_app_kit/dropdown.py src/desktop_app_kit/startup_error.py src/desktop_app_kit/power_manager.py`
- [ ] Supprimer les scripts redondants déjà portés par `TestsRunner` (`tools/check_code_rules.py`, `tools/fix_docs_and_svg_urls.py`).
- [ ] Supprimer les façades transitoires (`gui_widgets.py` et sa surcharge `CTkButton.cget`, `gui_dropdown.py`, `gui_startup_error.py`, `power_manager.py`, `deanon_vault.py`, `contact_grouping_service.py`, `sibling_bootstrap.py`) en appelant directement `desktop_app_kit`, `text_anonymizer` et `contact_normalizer`.

### Lot 4 — Architecture GUI : Factorisation async, Caches & Découpage > 250 lignes (Option B)
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_sms_table_mixin.py doc_anonymizer/gui_chat_loader_mixin.py doc_anonymizer/gui_sms_filter_page.py doc_anonymizer/gui_contacts_export_page.py doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_pages_secondary.py doc_anonymizer/gui_deanon_page_mixin.py doc_anonymizer/gui_deanon_actions_mixin.py doc_anonymizer/text_utils.py doc_anonymizer/contact_items_cache.py doc_anonymizer/comm_cache_index.py doc_anonymizer/email_archive_scanner.py tools/copy_unmasked_transcriptions.py`
- [ ] Factoriser le chargement asynchrone des listes (`setup`, `sms`, `chats`, `contacts_export`) et le rafraîchissement au focus (`gui_window_lifecycle.py`) dans un orchestrateur unique en supprimant la détection `"unittest" in sys.modules` du code applicatif.
- [ ] Unifier les caches disque (`.emails_index_cache.json`, `.contacts_items_cache.json`, `.sms_numbers_cache.json`, `.chats_filter_cache.json`) autour d'un socle commun de signature et d'écriture atomique, et centraliser l'énumération des sources actives (`sources_dir` + `linked_sources.json`).
- [ ] Placer le bandeau de chargement dans un conteneur fixe hors du `Canvas` scrollable et factoriser le gabarit commun des écrans paginés (`gui_sms_filter_page.py`, `gui_contacts_export_page.py`, `gui_deanon_page_mixin.py`).
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §2.3]** Remplacer progressivement l'empilement des mixins GUI par des composants d'écrans autonomes conservant leur état en mémoire tant que le dossier reste ouvert, et découper les modules > 250 lignes.

### Lot 5 — Qualité des tests : Désenchevêtrement & Cas limites critiques
* **Commande d'export :**
  `export AnonVault -s TODO.md tests/gui_test_helpers.py tests/test_desktop_app_kit_bridge_and_coverage.py tests/test_fix_docs_and_svg_urls.py tests/test_coverage_gui_internals.py tests/test_residual_fuzzy_and_cli_tools.py`
- [ ] Purger les tests des façades et outils supprimés au Lot 3, remplacer le monkey-patching global de `tk.Misc` dans `tests/gui_test_helpers.py` par un gestionnaire de contexte ciblé, et découpler les tests des attributs privés (`app._*`) et hôtes factices (`_Dummy*Host`).
- [ ] Ajouter les scénarios critiques manquants : régulation des notifications rapides (`make_throttled_ui_progress`), bascule de dossier A -> B en cours de scan asynchrone sans fuite d'état, parcours GUI complet en mode asynchrone réel sous Xvfb sans deadlock X11, et résilience sur archives `.pst`/`.xml`/`.pdf` corrompues ou verrouillées (`PermissionError`).
### Lot 5 bis (AUDIT & RÉVERSIBILITÉ) — Révision Étape 7 & Désanonymisation unique (Étape 9)
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/audit_review_service.py doc_anonymizer/audit_state_manager.py doc_anonymizer/gui_audit_page.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/deanon_catalog_loader.py doc_anonymizer/deanonymizer.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §5.2]** Ajouter à l'Étape 7 la barre de filtres segmentée (`À vérifier / Masqués / Ignorés / Tous`) permettant de revoir et modifier toute décision avant relance.
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §6.1]** À l'Étape 9, sélectionner automatiquement en *Correspondance unique* toute identité sans ambiguïté dans le dossier sans proposer d'homonymes théoriques.

### Lot 6 — Étape 2 : Filtres cumulatifs & Domaines
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_pages_filters.py doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_contact_table_helpers.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/gui_dropdown.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut (`Tous` / `À trier` / `Gardés` / `Mis de côté`) et le filtre de type (`Tous types` / `Carnets initiaux` / `Découverts` / `Fusionnés` / `Non fusionnés`) à l'Étape 2.
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §1.1]** Implémenter le regroupement du filtre par domaine des contacts (Étape 2) : afficher `Sans domaine (N)`, les domaines principaux (≥ 2 contacts, top 15), et regrouper les domaines isolés sous `Autres domaines (N)` avec défilement.

### Lot 7 — Profils d'anonymisation & Diagnostic santé démarrage
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md gui_anonymizer.py doc_anonymizer/workspace_settings_dialog.py doc_anonymizer/workspace_manager.py doc_anonymizer/config_manager.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/comm_extractors.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §2.1]** Implémenter l'export/import de « Profils d'anonymisation » réutilisables (`contacts_manuels.txt` + `mots_exclus_dossier.txt` + réglages INI + `contacts_decisions.json`).
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §2.2]** Ajouter un diagnostic de santé silencieux au démarrage (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers temporaires orphelins (`.tmp_shared_*.txt`).

### Lot 8 — Ergonomie UI : Tokens, Barre latérale, Tri & Zoom
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/gui_tables_mixin.py`
- [ ] Cocher `✓` les étapes complétées dans la barre latérale, persister le tri des tableaux dans `.ui_preferences.json`, adapter le libellé en Mode Avocat et rendre le `wraplength` dynamique au zoom.

### Lot 8 bis (ITÉRATION IA) — Lots ciblés Étape 10 & Réorganisation Étape 8
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_lawyer_pack_mixin.py doc_anonymizer/batch_splitter.py doc_anonymizer/batch_writer.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §6.2]** Ajouter à l'Étape 10 le bouton **« Générer un lot IA ciblé »** créant un sous-dossier isolé (`results/cible_ia_01/batch_01/`…) à partir des pièces cochées dans le retour IA.
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §4.3]** Ajouter à l'Étape 8 le sélecteur de série (`Lots complets (Étape 6)` vs `Lot ciblé IA #N (Étape 10)`, masqué si une seule série existe) et l'outil **« Réorganiser les lots... »** pour regrouper ou exploser les lots selon un nombre fixe de fichiers (`1`, `5`, `10`, `20` ou `1 seul dossier`).

### Lot 9 — Accessibilité : Contraste élevé, Lecteur d'écran & Clavier
* **Commandes d'export :**
  - `export AnonVault -m code -s TODO.md doc_anonymizer/gui_widgets.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_pages.py doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_dialogs.py`
  - `export DesktopAppKit -m code -s src/desktop_app_kit/theme.py src/desktop_app_kit/widgets.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §3.2 & §3.3]** Ajouter les thèmes « Contraste élevé » (Clair & Sombre au choix), renforcer les annonces d'état en mode lecteur d'écran (`SCREEN_READER_MODE`), et compléter la navigation clavier (`Ctrl+G` / `Ctrl+I` / `Ctrl+U` uniquement avec focus tableau, `Échap` contextuel + fermeture des modales, `Gauche`/`Droite` sur `CleanSegmentedTabs`, focus `Tab` visible, aide-mémoire `F1`).

### Lot 9 bis — Étape 7 : Signalement des villes par dossier
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/audit_review_service.py doc_anonymizer/gui_audit_page.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/workspace_ini_builder.py doc_anonymizer/config_paths_helper.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md` §5.1]** Ajouter à l'Étape 7 l'action **« C'est une ville »** enregistrant la commune dans `contacts/villes_ajoutees_dossier.txt` (en complément de `contacts/mots_exclus_dossier.txt` pour « Ignorer ») afin de masquer la ville dans le dossier et de conserver des fichiers propres prêts à être relus pour enrichir le dictionnaire officiel.

### Lot 10 — Documentation : Badges CI dans `README.md`
* **Commande d'export :**
  `export AnonVault -m skeleton -s README.md`
- [ ] Ajouter dans `README.md` les badges d'état CI (GitHub Actions) des projets frères (`DesktopAppKit`, `DocumentExtractor`, `ContactsNormalizer`, `TextAnonymizer`, `AudioTranscriber`, `TestsRunner`).
