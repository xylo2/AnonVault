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

## Reste à faire (Prochaines étapes par lots)

### Lot 3 — Architecture : Suppression des rustines et façades transitoires (Option A)
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md tools/check_code_rules.py tools/fix_docs_and_svg_urls.py tools/run_tests_clip.py doc_anonymizer/gui_widgets.py doc_anonymizer/gui_dropdown.py doc_anonymizer/gui_startup_error.py doc_anonymizer/power_manager.py doc_anonymizer/deanon_vault.py doc_anonymizer/contact_grouping_service.py doc_anonymizer/sibling_bootstrap.py`
- [ ] Supprimer les scripts redondants déjà portés par
  `TestsRunner` (`tools/check_code_rules.py`,
  `tools/fix_docs_and_svg_urls.py`).
- [ ] Supprimer les façades transitoires (`gui_widgets.py` et sa
  surcharge `CTkButton.cget`, `gui_dropdown.py`,
  `gui_startup_error.py`, `power_manager.py`,
  `deanon_vault.py`, `contact_grouping_service.py`,
  `sibling_bootstrap.py`) en appelant directement
  `desktop_app_kit`, `text_anonymizer` et `contact_normalizer`.

### Lot 4 — Architecture GUI : Factorisation async, Caches & Découpage > 250 lignes (Option B)
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_sms_table_mixin.py doc_anonymizer/gui_chat_loader_mixin.py doc_anonymizer/gui_sms_filter_page.py doc_anonymizer/gui_contacts_export_page.py doc_anonymizer/gui_dossier_builder_page.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_pages_secondary.py doc_anonymizer/gui_deanon_page_mixin.py doc_anonymizer/gui_deanon_actions_mixin.py doc_anonymizer/text_utils.py doc_anonymizer/contact_items_cache.py doc_anonymizer/comm_cache_index.py doc_anonymizer/email_archive_scanner.py tools/copy_unmasked_transcriptions.py`
- [ ] Factoriser le chargement asynchrone des listes (`setup`,
  `sms`, `chats`) dans un orchestrateur unique en supprimant la
  détection `"unittest" in sys.modules` du code applicatif.
- [ ] Unifier les caches disque (`.emails_index_cache.json`,
  `.contacts_items_cache.json`, `.sms_numbers_cache.json`,
  `.chats_filter_cache.json`) autour d'un socle commun de
  signature et d'écriture atomique, et centraliser l'énumération
  des sources actives (`sources_dir` + `linked_sources.json`).
- [ ] Placer le bandeau de chargement dans un conteneur fixe hors
  du `Canvas` scrollable et factoriser le gabarit commun des
  écrans paginés (`gui_sms_filter_page.py`,
  `gui_contacts_export_page.py`, `gui_deanon_page_mixin.py`).
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.3]** Remplacer progressivement l'empilement des mixins GUI
  par des composants d'écrans autonomes conservant leur état en
  mémoire tant que le dossier reste ouvert, et découper les
  modules > 250 lignes (`gui_contacts_export_page.py`,
  `gui_dossier_builder_page.py`, `gui_navigation_mixin.py`,
  `gui_pages_secondary.py`, `gui_deanon_actions_mixin.py`,
  `text_utils.py`, `tools/copy_unmasked_transcriptions.py`).

### Lot 4b — Qualité des tests : Désenchevêtrement & Cas limites critiques
* **Commande d'export :**
  `export AnonVault -s TODO.md tests/test_desktop_app_kit_bridge_and_coverage.py tests/test_fix_docs_and_svg_urls.py tests/test_coverage_gui_internals.py tests/test_residual_fuzzy_and_cli_tools.py`
- [ ] Purger les tests des façades et outils supprimés au Lot 3
  (`test_desktop_app_kit_bridge_and_coverage.py`,
  `test_fix_docs_and_svg_urls.py`) et remplacer les hôtes factices
  `_Dummy*Host` par des parcours réels sur `acquire_shared_gui_app`.
- [ ] Ajouter les scénarios critiques manquants : régulation des
  notifications rapides (`make_throttled_ui_progress`), bascule de
  dossier A -> B en cours de scan asynchrone sans fuite d'état,
  parcours GUI complet en mode asynchrone réel sous Xvfb sans
  deadlock X11, et résilience sur archives `.pst`/`.xml`/`.pdf`
  corrompues ou verrouillées (`PermissionError`).

### Lot 5 — Étape 2 : Filtres cumulatifs & Domaines
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_pages_filters.py doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_contact_table_helpers.py doc_anonymizer/gui_contact_actions_mixin.py doc_anonymizer/gui_dropdown.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut
  (`Tous` / `À trier` / `Gardés` / `Mis de côté`) et le filtre de
  type (`Tous types` / `Carnets initiaux` / `Découverts` /
  `Fusionnés` / `Non fusionnés`) à l'Étape 2.
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §1.1]** Implémenter le regroupement du filtre par domaine des
  contacts (Étape 2) : afficher `Sans domaine (N)`, les domaines
  principaux (≥ 2 contacts, top 15), et regrouper les domaines
  isolés sous `Autres domaines (N)` avec défilement.

### Lot 6 — Profils d'anonymisation & Diagnostic santé démarrage
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md gui_anonymizer.py doc_anonymizer/workspace_settings_dialog.py doc_anonymizer/workspace_manager.py doc_anonymizer/config_manager.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/comm_extractors.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.1]** Implémenter l'export/import de « Profils d'anonymisation »
  réutilisables (`contacts_manuels.txt` + `mots_exclus_dossier.txt`
  + réglages INI + `contacts_decisions.json`).
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.2]** Ajouter un diagnostic de santé silencieux au démarrage
  (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers
  temporaires orphelins (`.tmp_shared_*.txt`).

### Lot 7 — Ergonomie UI : Tokens, Barre latérale, Tri & Zoom
* **Commande d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_navigation_mixin.py doc_anonymizer/gui_export_page_mixin.py doc_anonymizer/gui_audit_export_mixin.py doc_anonymizer/gui_tables_mixin.py`
- [ ] Cocher `✓` les étapes complétées dans la barre latérale,
  persister le tri des tableaux dans `.ui_preferences.json`,
  adapter le libellé en Mode Avocat et rendre le `wraplength`
  dynamique au zoom.

### Lot 8 — Accessibilité : Contraste élevé, Lecteur d'écran & Clavier
* **Commandes d'export :**
  `export AnonVault -m code -s TODO.md doc_anonymizer/gui_widgets.py doc_anonymizer/gui_window_lifecycle.py doc_anonymizer/gui_pages.py doc_anonymizer/gui_sidebar_mixin.py doc_anonymizer/gui_dialogs.py` et `export DesktopAppKit -m code -s desktop_app_kit/theme.py desktop_app_kit/widgets.py`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §4.1 & §4.2]** Ajouter les thèmes « Contraste élevé » (Clair &
  Sombre au choix), renforcer les annonces d'état en mode lecteur
  d'écran (`SCREEN_READER_MODE`), et compléter la navigation
  clavier (`Ctrl+G` / `Ctrl+I` / `Ctrl+U` uniquement avec focus
  tableau, `Échap` contextuel + fermeture des modales,
  `Gauche`/`Droite` sur `CleanSegmentedTabs`, focus `Tab` visible,
  aide-mémoire `F1`).

### Lot 9 — Documentation : Badges CI dans `README.md`
* **Commande d'export :**
  `export AnonVault -m skeleton -s README.md`
- [ ] Ajouter dans `README.md` les badges d'état CI (GitHub
  Actions) des projets frères (`DesktopAppKit`,
  `DocumentExtractor`, `ContactsNormalizer`, `TextAnonymizer`,
  `AudioTranscriber`, `TestsRunner`).
