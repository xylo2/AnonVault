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

### Lot 6 — Étape 2 : Filtres cumulatifs & Domaines
* **Commande d'export :**
  'export AnonVault -m code -s TODO.md doc_anonymizer/gui_pages_filters.py doc_anonymizer/gui_tables_mixin.py doc_anonymizer/gui_contact_table_helpers.py doc_anonymizer/gui_contact_actions_mixin.py'
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.2]** Séparer et rendre cumulatifs les 4 onglets de statut ('Tous' / 'À trier' / 'Gardés' / 'Mis de côté') et le filtre de type ('Tous types' / 'Carnets initiaux' / 'Découverts' / 'Fusionnés' / 'Non fusionnés') à l'Étape 2.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §1.1]** Implémenter le regroupement du filtre par domaine des contacts (Étape 2) : afficher 'Sans domaine (N)', les domaines principaux (≥ 2 contacts, top 15), et regrouper les domaines isolés sous 'Autres domaines (N)' avec défilement.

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
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §6.2]** Ajouter à l'Étape 10 le bouton **« Générer un lot IA ciblé »** créant un sous-dossier isolé ('results/cible_ia_01/batch_01/'…) à partir des pièces cochées dans le retour IA.
- [ ] **[Arbitrage validé — 'SPECIFICATIONS_FONCTIONNELLES.md' §4.3]** Ajouter à l'Étape 8 le sélecteur de série ('Lots complets (Étape 6)' vs 'Lot ciblé IA #N (Étape 10)', masqué si une seule série existe) et l'outil **« Réorganiser les lots... »** pour regrouper ou exploser les lots selon un nombre fixe de fichiers ('1', '5', '10', '20' ou '1 seul dossier').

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
