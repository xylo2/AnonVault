# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module batch_writer.py — regroupement par budget global de tokens par dossier."""

import os
from typing import List
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.batch_splitter import estimate_tokens
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from doc_anonymizer.text_utils import DocumentTextUtils


class AnonymizedBatchWriter:
    """
    Gère le découpage par lots (batch_XX/anonymized_part_XXX.txt) selon un
    budget global en tokens par dossier et leur écriture atomique.
    """

    def __init__(
        self,
        config: PipelineConfig,
        audit: AuditAndStateManager,
        source_mapper: SourceMappingManager,
    ) -> None:
        """Initialise les tampons de lot et les compteurs du répertoire courant."""
        self.config: PipelineConfig = config
        self.audit: AuditAndStateManager = audit
        self.source_mapper: SourceMappingManager = source_mapper
        self.current_chunk: List[str] = []
        self.current_chunk_keys: List[str] = []
        self.current_size: int = 0
        self.current_tokens: int = 0
        self.current_folder_num: int = 1
        self.current_folder_tokens: int = 0
        self.current_folder_files: int = 0
        self._sync_folder_state_from_disk()

    def _sync_folder_state_from_disk(self) -> None:
        """Aligne le numéro de répertoire batch_XX et son occupation sur le disque."""
        res_dir: str = self.config.results_dir
        if not res_dir or not os.path.isdir(res_dir):
            self.current_folder_num = max(
                1, ((self.audit.file_idx - 1) // self.config.files_per_folder) + 1
            )
            return
        existing_nums: List[int] = []
        for entry in os.listdir(res_dir):
            if entry.startswith("batch_") and os.path.isdir(
                os.path.join(res_dir, entry)
            ):
                suffix: str = entry.split("_", 1)[1]
                if suffix.isdigit():
                    existing_nums.append(int(suffix))
        if not existing_nums:
            self.current_folder_num = 1
            return
        last_num: int = max(existing_nums)
        last_dir: str = os.path.join(res_dir, f"batch_{last_num:02d}")
        used_tokens: int = 0
        used_files: int = 0
        for fname in sorted(os.listdir(last_dir)):
            if not fname.lower().endswith(".txt"):
                continue
            used_files += 1
            try:
                with open(
                    os.path.join(last_dir, fname),
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                ) as f_in:
                    used_tokens += estimate_tokens(f_in.read())
            except OSError:
                continue
        if used_tokens >= self.config.max_batch_tokens:
            self.current_folder_num = last_num + 1
            self.current_folder_tokens = 0
            self.current_folder_files = 0
        else:
            self.current_folder_num = last_num
            self.current_folder_tokens = used_tokens
            self.current_folder_files = used_files

    def add_block(self, block: str, anon_header_path: str) -> None:
        """Ajoute un bloc anonymisé et bascule de fichier/dossier au plafond."""
        block_bytes: int = len(block.encode("utf-8"))
        block_tokens: int = estimate_tokens(block)
        max_tokens: int = self.config.max_batch_tokens
        if self.current_chunk and (
            self.current_tokens + block_tokens > max_tokens
            or self.current_size + block_bytes > self.config.max_batch_bytes
            or len(self.current_chunk) >= self.config.max_batch_files
        ):
            self.flush()
        if (
            self.current_folder_files > 0
            and self.current_folder_tokens + block_tokens > max_tokens
        ):
            self.current_folder_num += 1
            self.current_folder_tokens = 0
            self.current_folder_files = 0
        self.current_chunk.append(block)
        self.current_chunk_keys.append(anon_header_path)
        self.current_size += block_bytes
        self.current_tokens += block_tokens

    def flush(self) -> None:
        """Écrit sur disque le fichier courant et met à jour le mapping et l'audit."""
        if not self.current_chunk:
            return
        batch_folder: str = os.path.join(
            self.config.results_dir, f"batch_{self.current_folder_num:02d}"
        )
        os.makedirs(batch_folder, exist_ok=True)
        out_file: str = os.path.join(
            batch_folder, f"{self.config.file_prefix}part_{self.audit.file_idx:03d}.txt"
        )
        merged_content: str = "".join(self.current_chunk)
        DocumentTextUtils.atomic_write_text(out_file, merged_content)
        self.source_mapper.update_batch_for_keys(self.current_chunk_keys, out_file)
        self.source_mapper.save()
        count: int = self.audit.write_report()
        self.audit.save()
        print(
            f"    [+] LOT ÉCRIT : '{out_file}' (~{self.current_tokens} tokens,"
            f" Audit : {count} nom(s))",
            flush=True,
        )
        self.current_folder_tokens += self.current_tokens
        self.current_folder_files += 1
        if self.current_folder_tokens >= self.config.max_batch_tokens:
            self.current_folder_num += 1
            self.current_folder_tokens = 0
            self.current_folder_files = 0
        self.audit.file_idx += 1
        self.current_chunk.clear()
        self.current_chunk_keys.clear()
        self.current_size = 0
        self.current_tokens = 0
