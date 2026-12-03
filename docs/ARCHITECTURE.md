# Architecture Technique : Chaîne d'Anonymisation Documentaire

> **Navigation :** [← Retour au README](../README.md) | [Guide pas-à-pas](../GUIDE_UTILISATION.md) | [Guide d'utilisation](GUIDE_UTILISATION.md) | **Guides d'export :** [Contacts & E-mails](exports/CONTACTS_ET_EMAILS.md) • [Google Chat & Teams](exports/MESSAGERIES_PRO.md) • [WhatsApp, Messenger & Signal](exports/MESSAGERIES_PERSO.md)

## 1. Vue d'ensemble du système

L'écosystème repose sur **AnonVault** (`doc_anonymizer/`, `common/`, `gui_anonymizer.py`) et **quatre librairies externes autonomes** sous licence GNU GPL v3 : **[DocumentExtractor](https://github.com/xylo2/DocumentExtractor)** (`document_extractor`), **[ContactsNormalizer](https://github.com/xylo2/ContactsNormalizer)** (`contact_normalizer`), **[TextAnonymizer](https://github.com/xylo2/TextAnonymizer)** (`text_anonymizer`) et **[AudioTranscriber](https://github.com/xylo2/AudioTranscriber)** (`audio_transcriber`). Chaque dossier créé via l'interface dispose de son espace isolé sous `dossiers/<nom>/` avec son propre `config.ini`, tandis qu'en ligne de commande les lanceurs (`run_contacts.py`, `run_documents.py`) utilisent `config.ini` ou `--config <chemin>`.

```text
+----------------------------------------------------------------------+

|              RESSOURCES PARTAGÉES (RACINE & DATA/)                   |
| [venv/] | [requirements.txt] | [.gitignore] | [common/core_utils.py] |
| [data/prenoms.txt, villes_masquees.txt, collisions_noms.txt, ...]    |
| [gui_anonymizer.py] <-> [dossiers/<nom>/config.ini] <-> [CLI runners]|
+--------|----------------------------------------|--------------------+

         |                                        |
         v                                        v
+----------------------------------+   +-------------------------------+

| LIBRAIRIE : ContactsNormalizer   |   | APPLICATION : doc_anonymizer  |
| [input_contacts/*.csv, *.vcf]    |   | [input_documents/]            |
|        |                         |   |        |                      |
|        v                         |   |        v (DocumentExtractor)  |
| Extraction -> Anonymisation      |   | [extracted_texts/AAAA-MM/...] |
| -> Pré-scan chats/mails & Fusion |   |        | (AudioTranscriber)   |
|        |                         |   |        v (TextAnonymizer)     |
|        +-> [.intermediates/*]    |   | Masquage & Coffre réversible  |
|        +-> [output_contacts/     |   |        +-> [batch_XX/*.txt]   |
|             contacts.txt]        |   |        +-> [audits/*.txt,     |
+----------------------------------+   |             deanon_vault.json]|

                                       |        +-> [pack_avocat/*]    |
                                       +-------------------------------+
```

## 2. Socle commun (`common/`), modules clés et librairies

* **`common/core_utils.py` (`SharedCoreUtils`)** : normalisation Unicode (NFKD), téléphones français (`0XXXXXXXXX`), suppression des alias `+...` sur les e-mails, écriture atomique sur disque et inhibition de mise en veille.
* **`doc_anonymizer/doc_extractor_bridge.py` & librairie externe `document_extractor`** : délègue l'extraction multi-formats (PDF, Office, images OCR, agendas ICS, SMS XML, courriels `.mbox`/`.eml`, archives Outlook `.pst`/`.ost`/`.msg` et messageries) au paquet autonome [DocumentExtractor](https://github.com/xylo2/DocumentExtractor).
* **`doc_anonymizer/deanon_vault.py` & librairie externe `text_anonymizer`** : délègue le coffre de réversibilité (`DeanonVaultManager`) au paquet autonome [TextAnonymizer](https://github.com/xylo2/TextAnonymizer) (stdlib pure, masquage contextuel, NER civilités/noms et restitution par sentinelles).
* **`doc_anonymizer/comm_extractors.py` & librairie externe `audio_transcriber`** : délègue la transcription audio/vidéo et Audacity `.aup3` ainsi que la diarisation multi-interlocuteurs (`Interlocuteur_1`, `Interlocuteur_2`...) au paquet externe [AudioTranscriber](https://github.com/xylo2/AudioTranscriber) (`faster-whisper` + séparation stéréo/spectrale NumPy hors-ligne).
* **`doc_anonymizer/extraction_runner.py` & `doc_anonymizer/extraction_helpers.py`** : orchestration parallèle de l'extraction (`DocumentExtractionRunner`), chargement des listes blanches (`ExtractionFilterLoader`) et rapports finaux (`ExtractionReportWriter`).
* **`doc_anonymizer/sensitive_masker.py` & `doc_anonymizer/masker_lexicons.py`** : moteur de masquage contextuel multi-passes (`SensitiveTextMasker`) et dictionnaires lexicaux (`MaskerLexicons`).
* **`doc_anonymizer/audit_state_manager.py` & `doc_anonymizer/audit_lexicons.py`** : détection des noms résiduels, rapprochement phonétique, persistance JSON (`AuditAndStateManager`) et stopwords (`AuditLexicons`).
* **`doc_anonymizer/ai_followup_prompt.py` & `doc_anonymizer/gui_ai_followup_dialog.py`** : extraction des demandes complémentaires formulées par l'IA (`AiFollowupPromptBuilder`) et assistant de relance anonymisée (`AiFollowupPromptDialog`).
* **`gui_anonymizer.py` & `doc_anonymizer/gui_*.py`** : interface Tkinter guidée modulaire (`AnonymizerGuiApp`, `AnonymizerGuiController`, `GuiGateMixin`, `GuiIngestMixin`, `GuiPagesMixin`, `GuiPagesFiltersMixin`, `GuiDeanonActionsMixin`, `BeforeAfterPreviewDialog`, `ExportGuideDialog`, `CleanDropdown`).
* **`doc_anonymizer/dossier_exporter.py` (`LawyerDossierExporter`)** : génère le Pack Avocat nominatif et chronologique (`Recueil_Chronologique_Avocat.docx`, `Bordereau_des_Pieces.csv`, `Pieces_Numerotees/` avec originaux audio/images côte à côte et `Pack_Avocat_Complet.zip`).
* **`tools/`** : `copy_unmasked_transcriptions.py`, `complete_manual_contacts.py`, `sync_contacts.py`, `restore_transcription_names.py`, `generate_app_icon.py`, `install_desktop_shortcut.py`, `generate_pdf_guide.py`, `fix_docs_and_svg_urls.py`, `check_code_rules.py` et `run_tests_clip.py`.

---

## 3. Persistance et reprise incrémentale

* **Extraction (`extracted_texts/`)** : `.extraction_state.txt` (chemins déjà extraits), `.sms_state.txt` (numéros SMS traités) et `.email_state.txt`.
* **Anonymisation (`anonymized_results/`)** : `.anonymization_state.json` mémorise l'avancement à chaque lot écrit (`batch_XX/anonymized_part_XXX.txt`), les statistiques du tableau de bord, le coffre de réversibilité (`audits/deanon_vault.json`) et la traçabilité (`audits/source_files_mapping.json`).
