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

### Lot 2 — Qualité : Assainissement de la suite de tests
* **Export optimal :** mode `tests` | sous-dossiers :
  `tests/test_watch_clipboard.py`,
  `tests/test_cleanup_duplicate_dir.py`,
  `tests/test_dependencies_and_workflows.py`,
  `tests/test_boost_coverage_85.py`,
  `tests/test_boost_global_coverage.py`,
  `tests/test_coverage_floor_85.py` | contrats frères : aucun
- [ ] Renommer `tests/test_watch_clipboard.py` en
  `tests/test_calendar_ics_extractor.py`, fusionner
  `tests/test_cleanup_duplicate_dir.py` dans
  `tests/test_dependencies_and_workflows.py`, et remplacer les
  tests fourre-tout (`test_boost_coverage_85.py`,
  `test_boost_global_coverage.py`, `test_coverage_floor_85.py`)
  par des tests métier ciblés vérifiant des comportements réels.

### Lot 3 — Architecture : Rapatriement & suppression des rustines
* **Export optimal :** mode `code` **par dépôt cible** (3
  sous-lots : `ContactsNormalizer`, `TextAnonymizer`,
  `TestsRunner` + nettoyage adaptateurs `AnonVault`) | contrats
  frères : cochés
- [ ] Rapatrier les briques métier vers les projets frères et
  supprimer les adaptateurs de compatibilité (`sensitive_masker.py`,
  `extraction_runner.py`, `gui_widgets.py`) :
  - `ContactsNormalizer` : fusion/défusion JSON
    (`contact_grouping_service.py`), parseur catalogue
    (`contact_catalog_parser.py`) et inférence e-mail
    (`discovered_contacts_builder.py`).
  - `TextAnonymizer` : caviardage visuel PDF
    (`pdf_visual_redactor.py`), assainissement de journaux
    (`log_sanitizer.py`) et assistant de relance IA
    (`ai_followup_prompt.py`).
  - `TestsRunner` : mutualisation des scripts d'audit et de
    lancement (`tools/check_code_rules.py`,
    `tools/fix_docs_and_svg_urls.py`, `tools/run_tests_clip.py`).
### Lot 4 — Architecture GUI & Découpage des modules > 250 lignes
* **Export optimal :** mode `code` **fichier par fichier** (1
  module cible à la fois) | contrats frères : `DesktopAppKit`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.3]** Remplacer progressivement l'empilement des mixins GUI
  par des composants d'écrans autonomes conservant leur état en
  mémoire tant que le dossier reste ouvert, et découper les
  modules > 250 lignes (`dossier_exporter.py`,
  `contact_csv_importer.py`, `contact_discovery_loader.py`,
  `deanon_catalog_loader.py`, `config_manager.py`,
  `gui_dialogs.py`, `linked_sources_manager.py`, `text_utils.py`,
  `workspace_manager.py`, `common/core_utils.py`,
  `pipeline_runner.py`).

### Lot 5 — Étape 2 : Filtres cumulatifs & Domaines
* **Export optimal :** mode `code` | sous-dossiers :
  `doc_anonymizer/gui_pages_filters.py`,
  `doc_anonymizer/gui_tables_mixin.py`,
  `doc_anonymizer/gui_contact_table_helpers.py`,
  `doc_anonymizer/gui_contact_actions_mixin.py`,
  `doc_anonymizer/gui_dropdown.py` | contrats frères :
  `DesktopAppKit`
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
* **Export optimal :** mode `code` | sous-dossiers :
  `gui_anonymizer.py`,
  `doc_anonymizer/workspace_settings_dialog.py`,
  `doc_anonymizer/workspace_manager.py`,
  `doc_anonymizer/config_manager.py`,
  `doc_anonymizer/gui_window_lifecycle.py`,
  `doc_anonymizer/comm_extractors.py` | contrats frères :
  `DocumentExtractor`, `AudioTranscriber`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.1]** Implémenter l'export/import de « Profils d'anonymisation »
  réutilisables (`contacts_manuels.txt` + `mots_exclus_dossier.txt`
  + réglages INI + `contacts_decisions.json`).
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §2.2]** Ajouter un diagnostic de santé silencieux au démarrage
  (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers
  temporaires orphelins (`.tmp_shared_*.txt`).

### Lot 7 — Ergonomie UI : Tokens, Barre latérale, Tri & Zoom
* **Export optimal :** mode `code` | sous-dossiers :
  `doc_anonymizer/gui_sidebar_mixin.py`,
  `doc_anonymizer/gui_navigation_mixin.py`,
  `doc_anonymizer/gui_export_page_mixin.py`,
  `doc_anonymizer/gui_audit_export_mixin.py`,
  `doc_anonymizer/gui_tables_mixin.py` | contrats frères :
  `DesktopAppKit`
- [ ] Afficher le nombre estimé de tokens IA par lot à l'Étape 8,
  cocher `✓` les étapes complétées dans la barre latérale,
  persister le tri des tableaux dans `.ui_preferences.json`,
  adapter le libellé en Mode Avocat et rendre le `wraplength`
  dynamique au zoom.

### Lot 8 — Accessibilité : Contraste élevé, Lecteur d'écran & Clavier
* **Export optimal :** mode `code` (2 dépôts) | sous-dossiers
  `AnonVault` : `doc_anonymizer/gui_widgets.py`,
  `doc_anonymizer/gui_window_lifecycle.py`,
  `doc_anonymizer/gui_pages.py`,
  `doc_anonymizer/gui_sidebar_mixin.py`,
  `doc_anonymizer/gui_dialogs.py` + sous-dossiers `DesktopAppKit`
  : `desktop_app_kit/theme.py`, `desktop_app_kit/widgets.py` |
  contrats frères : `DesktopAppKit`
- [ ] **[Arbitrage validé — `SPECIFICATIONS_FONCTIONNELLES.md`
  §4.1 & §4.2]** Ajouter les thèmes « Contraste élevé » (Clair &
  Sombre au choix), renforcer les annonces d'état en mode lecteur
  d'écran (`SCREEN_READER_MODE`), et compléter la navigation
  clavier (`Ctrl+G` / `Ctrl+I` / `Ctrl+U` uniquement avec focus
  tableau, `Échap` contextuel + fermeture des modales,
  `Gauche`/`Droite` sur `CleanSegmentedTabs`, focus `Tab` visible,
  aide-mémoire `F1`).

### Lot 9 — Documentation : Badges CI dans `README.md`
* **Export optimal :** mode `skeleton` (ou fichier seul
  `README.md`) | contrats frères : aucun
- [ ] Ajouter dans `README.md` les badges d'état CI (GitHub
  Actions) des projets frères (`DesktopAppKit`,
  `DocumentExtractor`, `ContactsNormalizer`, `TextAnonymizer`,
  `AudioTranscriber`, `TestsRunner`).
