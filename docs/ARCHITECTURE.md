# Architecture Technique : Chaîne d'Anonymisation Documentaire

> **Navigation :** [← Retour au README](../README.md) | [Guide pas-à-pas](../GUIDE_UTILISATION.md) | [Guide d'utilisation](GUIDE_UTILISATION.md) | **Guides d'export :** [Contacts & E-mails](exports/CONTACTS_ET_EMAILS.md) • [Google Chat & Teams](exports/MESSAGERIES_PRO.md) • [WhatsApp, Messenger & Signal](exports/MESSAGERIES_PERSO.md)

## 1. Vue d'ensemble du système

L'écosystème repose sur **AnonVault** (`doc_anonymizer/`, `common/`, `gui_anonymizer.py`) et **quatre librairies externes autonomes** sous licence GNU GPL v3 : **[DocumentExtractor](https://github.com/xylo2/DocumentExtractor)** (`document_extractor`), **[ContactsNormalizer](https://github.com/xylo2/ContactsNormalizer)** (`contact_normalizer`), **[TextAnonymizer](https://github.com/xylo2/TextAnonymizer)** (`text_anonymizer`) et **[AudioTranscriber](https://github.com/xylo2/AudioTranscriber)** (`audio_transcriber`). Chaque affaire créée via l'interface dispose d'un espace isolé sous `dossiers/<nom>/` avec son propre `config.ini` et son dossier `contacts/`, tandis qu'en ligne de commande les lanceurs (`run_contacts.py`, `run_documents.py`) acceptent `--config <chemin>`.

    +----------------------------------------------------------------------+

    |              RESSOURCES PARTAGÉES (RACINE & DATA/)                   |
    | [.venv/] | [requirements.txt] | [common/core_utils.py]               |
    | [data/prenoms.txt, villes_masquees.txt, collisions_noms.txt, ...]    |
    | [gui_anonymizer.py] <-> [dossiers/<nom>/config.ini] <-> [CLI runners]|
    +--------|----------------------------------------|--------------------+

             |                                        |
             v                                        v
    +----------------------------------+   +-------------------------------+

    | LIBRAIRIE : ContactsNormalizer   |   | APPLICATION : doc_anonymizer  |
    | [input_contacts/*.csv, *.vcf]    |   | [input_documents/ + liens RO] |
    |        |                         |   |        |                      |
    |        v                         |   |        v (DocumentExtractor)  |
    | Extraction -> Anonymisation      |   | [transcriptions/AAAA-MM/...]  |
    | -> Pré-scan chats/mails & Fusion |   |        | (AudioTranscriber)   |
    |        |                         |   |        v (TextAnonymizer)     |
    |        +-> [.intermediates/*]    |   | Masquage & Coffre réversible  |
    |        +-> [contacts/            |   |        +-> [results/batch_XX] |
    |             contacts.txt]        |   |        +-> [audits/*.txt,     |
    +----------------------------------+   |             deanon_vault.json]|

                                           |        +-> [pack_avocat/*]    |
                                           +-------------------------------+
## 2. Socle commun (`common/`), modules clés et librairies

* **`common/core_utils.py` (`SharedCoreUtils`)** : normalisation Unicode (NFKD), téléphones français (`0XXXXXXXXX`), suppression des alias `+...` sur les e-mails, écriture atomique sur disque et inhibition de mise en veille.
* **`doc_anonymizer/sibling_bootstrap.py`** : amorçage centralisé des chemins des dépôts frères locaux (`TextAnonymizer`, `DocumentExtractor`, `ContactsNormalizer`, `AudioTranscriber`, `TestsRunner`) dans `sys.path`.
* **`doc_anonymizer/doc_extractor_bridge.py` & `document_extractor`** : délègue l'extraction multi-formats (PDF, Office, images OCR, agendas ICS, SMS XML, courriels `.mbox`/`.eml`, archives Outlook `.pst`/`.ost`/`.msg` et messageries) à [DocumentExtractor](https://github.com/xylo2/DocumentExtractor).
* **`doc_anonymizer/deanon_vault.py`, `deanonymizer.py` & `text_anonymizer`** : délègue le coffre de réversibilité (`DeanonVaultManager`), le masquage contextuel (`SensitiveTextMasker`) et la restitution nominative par sentinelles (`DocumentDeanonymizer`) à [TextAnonymizer](https://github.com/xylo2/TextAnonymizer).
* **`doc_anonymizer/comm_extractors.py` & `audio_transcriber`** : délègue la transcription audio/vidéo et Audacity `.aup3` ainsi que la diarisation multi-interlocuteurs (`Interlocuteur_1`, `Interlocuteur_2`...) à [AudioTranscriber](https://github.com/xylo2/AudioTranscriber) hors-ligne.
* **`doc_anonymizer/extraction_runner.py`, `extraction_writer.py` & `extraction_helpers.py`** : collecte et filtrage SHA-256 des sources (`ExtractedDocumentWriter`), listes blanches (`ExtractionFilterLoader`), orchestration parallèle (`DocumentExtractionRunner`) et bilans (`ExtractionReportWriter`).
* **`doc_anonymizer/pipeline_runner.py` & `pipeline_pool_helpers.py`** : ordonnancement parallèle multi-cœurs (`DocAnonymizerPipelineRunner`), pool de processus (`run_mp_anonymization_pool`), seconde passe sur contacts découverts et statistiques en direct.
* **`doc_anonymizer/contact_csv_importer.py`, `contact_discovery_loader.py` & `contact_grouping_service.py`** : gestion des carnets CSV/vCard, découverte dynamique depuis SMS/chats, fusion et défusion manuelle des fiches contacts.
* **`doc_anonymizer/workspace_manager.py`, `workspace_step1_scanner.py` & `workspace_reset_service.py`** : isolation des affaires sous `dossiers/<nom>/`, classement automatique à l'étape 1 et réinitialisation sélective des sorties.
* **`gui_anonymizer.py` & `doc_anonymizer/gui_*.py`** : interface Tkinter modulaire (`AnonymizerGuiApp`, `AnonymizerGuiController`, `GuiNavigationMixin`, `GuiSidebarMixin`, `GuiGateMixin`, `GuiIngestMixin`, `GuiStep1PrewarmMixin`, `GuiWorkspaceCountersMixin`, `GuiPagesMixin`, `GuiPagesFiltersMixin`, `GuiTablesMixin`, `GuiContactActionsMixin`, `GuiSmsTableMixin`, `GuiChatTableMixin`, `GuiRunnerMixin`, `GuiRunnerProgressMixin`, `GuiAuditExportMixin`, `GuiDeanonActionsMixin`, `GuiDossierBuilderPageMixin`, `CleanDropdown`).
* **`doc_anonymizer/dossier_exporter.py` & `metadata_cleaner.py`** : génération du Pack Avocat et du dossier complet IA (`LawyerDossierExporter`) avec purge des métadonnées cachées (`MetadataCleaner`).
* **`tools/`** : `copy_unmasked_transcriptions.py`, `complete_manual_contacts.py`, `sync_contacts.py`, `restore_transcription_names.py`, `generate_app_icon.py`, `install_desktop_shortcut.py`, `generate_pdf_guide.py`, `fix_docs_and_svg_urls.py`, `check_code_rules.py` et `run_tests_clip.py`.

## 3. Persistance et reprise incrémentale

* **Extraction (`transcriptions/`)** : `.extraction_state.txt` (chemins déjà extraits), `.sms_state.txt` et `.email_state.txt`.
* **Anonymisation (`results/`)** : `.anonymization_state.json` mémorise l'avancement à chaque lot écrit (`batch_XX/anonymized_part_XXX.txt`), les statistiques du tableau de bord, le coffre de réversibilité (`audits/deanon_vault.json`) et la traçabilité (`audits/source_files_mapping.json`).
