# Suivi des tâches — AnonVault

> **Consigne IA obligatoire :**
> 1. **Ordre de criticité** : évaluer et traiter les tâches par ordre décroissant de criticité (bugs bloquants et cohérence des données d'abord, puis ergonomie/performance, puis améliorations confort et refactorings).
> 2. **Granularité** : traiter les tâches **une par une**, sauf lorsqu'il est techniquement plus simple et plus fiable de regrouper plusieurs tâches étroitement liées dans le même lot.
> 3. **Validation & Nettoyage** : une tâche n'est considérée comme terminée qu'après **validation complète par les tests unitaires** (`run_tests_clip.py` sans warning ni régression) **et génération/validation du commit Git**. Toute tâche terminée doit être **supprimée de ce fichier `TODO.md`** (ne jamais conserver de cases cochées `[x]`).
> 4. **Arbitrages validés** : consulter `docs/SPECIFICATIONS_FONCTIONNELLES.md` avant toute proposition afin de ne jamais reposer une question déjà tranchée.

## Reste à faire (Prochaines étapes)

### 2. Ergonomie, Lisibilité, Performance & Interface utilisateur
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut (`Tous` / `À trier` / `Gardés` / `Mis de côté`) et le filtre de type (`Tous types` / `Carnets initiaux` / `Découverts` / `Fusionnés` / `Non fusionnés`) à l'Étape 2.
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §1.1]** Implémenter le regroupement du filtre par domaine des contacts (Étape 2) : afficher `Sans domaine (N)`, les domaines principaux (≥ 2 contacts, top 15), et regrouper les domaines isolés sous `Autres domaines (N)` avec défilement.
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §2.1]** Implémenter l'export/import de « Profils d'anonymisation » réutilisables (`contacts_manuels.txt` + `mots_exclus_dossier.txt` + réglages INI + `contacts_decisions.json`).
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §3.1]** Ouvrir un aperçu rapide au double-clic / `Entrée` à l'Étape 1 (20 premières lignes) et à l'Étape 4 (`ChatConversationPreviewDialog`, tout en gardant `Espace` pour basculer le statut).
- [ ] Afficher le nombre estimé de tokens IA par lot à l'Étape 8, afficher une coche `✓` sur les étapes complétées dans la barre latérale, persister le tri des tableaux dans `.ui_preferences.json`, adapter le libellé en Mode Avocat et rendre le `wraplength` dynamique au zoom.

### 3. Accessibilité, Architecture, Documentation & Qualité du code
- [ ] Ajouter dans `README.md` les badges d'état CI (GitHub Actions) des projets frères (`DesktopAppKit`, `DocumentExtractor`, `ContactsNormalizer`, `TextAnonymizer`, `AudioTranscriber`, `TestsRunner`).
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §4.1 & §4.2]** Ajouter les thèmes « Contraste élevé » (Clair & Sombre au choix), renforcer les annonces d'état en mode lecteur d'écran (`SCREEN_READER_MODE`), et compléter la navigation clavier (`Ctrl+G` / `Ctrl+I` / `Ctrl+U` uniquement avec focus tableau, `Échap` contextuel + fermeture des modales, `Gauche`/`Droite` sur `CleanSegmentedTabs`, focus `Tab` visible, aide-mémoire `F1`).
- [ ] **[Arbitrage validé — voir `docs/SPECIFICATIONS_FONCTIONNELLES.md` §2.2]** Ajouter un diagnostic de santé silencieux au démarrage (OCR/Whisper, affiché dans Paramètres) et la purge des fichiers temporaires orphelins (`.tmp_shared_*.txt`).
- [ ] Découper les modules > 250 lignes en commençant par `dossier_exporter.py` (341l -> collecte, rendu Word `.docx`, archivage ZIP), puis `contact_csv_importer.py`, `contact_discovery_loader.py`, `deanon_catalog_loader.py`, `config_manager.py`, `gui_dialogs.py`, `linked_sources_manager.py`, `text_utils.py`, `workspace_manager.py`, `common/core_utils.py` et `pipeline_runner.py`.
- [ ] Assainir la suite de tests : renommer `tests/test_watch_clipboard.py` en `tests/test_calendar_ics_extractor.py`, fusionner `tests/test_cleanup_duplicate_dir.py` dans `tests/test_dependencies_and_workflows.py`, et éclater les tests fourre-tout (`test_boost_coverage_85.py`, `test_boost_global_coverage.py`, `test_coverage_floor_85.py`) par domaine métier ciblé.
- [ ] Rapatrier les briques métier réutilisables vers les projets frères existants :
  - `ContactsNormalizer` : fusion/défusion JSON (`contact_grouping_service.py`), parseur catalogue (`contact_catalog_parser.py`) et inférence e-mail (`discovered_contacts_builder.py`).
  - `TextAnonymizer` : caviardage visuel PDF (`pdf_visual_redactor.py`), assainissement de journaux (`log_sanitizer.py`) et assistant de relance IA (`ai_followup_prompt.py`).
  - `TestsRunner` : mutualisation des scripts d'audit et de lancement (`tools/check_code_rules.py`, `tools/fix_docs_and_svg_urls.py`, `tools/run_tests_clip.py`).
