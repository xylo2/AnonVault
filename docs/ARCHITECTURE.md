# Architecture technique — AnonVault

## 1. Vue d'ensemble et modularité

AnonVault repose sur une architecture modulaire découplée en 4 briques externes autonomes (`DocumentExtractor`, `ContactsNormalizer`, `TextAnonymizer`, `AudioTranscriber`), un moteur métier (`doc_anonymizer/`) et une interface graphique Tkinter organisée par écrans et mixins (`gui_*.py`).

| Couche | Modules principaux | Responsabilité |
| :--- | :--- | :--- |
| **Points d'entrée** | `gui_anonymizer.py`, `run_documents.py`, `run_contacts.py` | Lancement GUI (9 étapes) et exécution CLI sans interface. |
| **Extraction & Cache** | `extraction_runner.py`, `doc_extractor_bridge.py`, `comm_cache_index.py`, `chat_prescanner.py` | Extraction multi-formats, pré-scan et cache disque. |
| **Contacts & Filtrage** | `contact_csv_importer.py`, `contact_grouping_service.py`, `sms_filter_manager.py`, `chat_filter_manager.py` | Normalisation, fusion/défusion et listes blanches. |
| **Anonymisation & Audit** | `anonymization_runner.py`, `sensitive_masker.py`, `audit_review_service.py`, `pdf_visual_redactor.py` | Masquage multi-passes, audit résiduel et caviardage PDF. |
| **Réversibilité & Export** | `deanon_vault.py`, `deanonymizer.py`, `dossier_exporter.py`, `clean_contacts_exporter.py` | Coffre JSON local, restitution nominative et Pack Avocat. |
| **Interface Tkinter** | `gui_pages*.py`, `gui_tables_mixin.py`, `gui_sms_table_mixin.py`, `gui_sms_actions_mixin.py`, `gui_chat_table_mixin.py` | Navigation guidée, tableaux paginés/triables et modales d'aperçu. |
| **Outils & Qualité** | `tools/run_tests_clip.py`, `tools/check_code_rules.py`, `tools/fix_docs_and_svg_urls.py` | Lanceur unifié (`--fix`, `--min-coverage`, `--failed-tests`) et audit AST. |

## 2. Flux de données et invariants de sécurité

1. **Isolation stricte par dossier** : chaque affaire possède son propre répertoire `dossiers/<Nom_Dossier>/` contenant `config.ini`, ses listes blanches (`whitelist_contacts.json`, `whitelist_chats.json`), ses carnets (`contacts.txt`, `contacts_manuels.txt`) et ses sorties.
2. **Lecture seule sur les sources** : les fichiers déposés ou liés (`linked_sources.json`) ne sont jamais modifiés ni déplacés.
3. **Chaîne d'exécution CLI des tests** : `tools/run_tests_clip.py` expose les mêmes options CLI que `TestsRunner` (`--fix`, `--min-coverage`, `--report-file`, `--coverage-file`, `--failed-tests`, `--no-clipboard`) et délègue à `tests_runner.run_cli`.
