# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Utilisateur_A

"""Module batch_writer.py — double plafond tokens et fichiers par dossier."""

import os
from typing import Dict, List
from doc_anonymizer.audit_state_manager import AuditAndStateManager
from doc_anonymizer.batch_splitter import estimate_tokens
from doc_anonymizer.config_manager import PipelineConfig
from doc_anonymizer.source_mapping_manager import SourceMappingManager
from doc_anonymizer.text_utils import DocumentTextUtils


class AnonymizedBatchWriter:
    """
    Gère le découpage par lots (batch_XX/anonymized_part_XXX.txt) selon un
    double plafond strict (budget tokens ou nombre de fichiers par dossier).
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

    def _folder_limit_reached(
        self, used_tokens: int, used_files: int, extra_tokens: int = 0
    ) -> bool:
        """Indique si le plafond de tokens ou de fichiers est atteint."""
        max_tokens: int = int(getattr(self.config, "max_batch_tokens", 60000))
        max_files: int = int(getattr(self.config, "files_per_folder", 10))
        if used_files > 0 and used_tokens + extra_tokens > max_tokens:
            return True
        if extra_tokens == 0 and used_tokens >= max_tokens:
            return True
        if max_files > 0 and used_files >= max_files:
            return True
        return False

    def _sync_folder_state_from_disk(self) -> None:
        """Aligne le numéro de répertoire batch_XX et son occupation sur le disque."""
        res_dir: str = self.config.results_dir
        if not res_dir or not os.path.isdir(res_dir):
            self.current_folder_num = 1
            return
        existing_nums: List[int] = [
            int(e.split("_", 1)[1])
            for e in os.listdir(res_dir)
            if e.startswith("batch_")
            and os.path.isdir(os.path.join(res_dir, e))
            and e.split("_", 1)[1].isdigit()
        ]
        if not existing_nums:
            self.current_folder_num = 1
            return
        last_num: int = max(existing_nums)
        last_dir: str = os.path.join(res_dir, f"batch_{last_num:02d}")
        used_tokens, used_files = self._measure_folder_usage(last_dir)
        if self._folder_limit_reached(used_tokens, used_files):
            self.current_folder_num = last_num + 1
            self.current_folder_tokens = 0
            self.current_folder_files = 0
        else:
            self.current_folder_num = last_num
            self.current_folder_tokens = used_tokens
            self.current_folder_files = used_files

    @staticmethod
    def _measure_folder_usage(folder_path: str) -> tuple[int, int]:
        """Calcule le nombre de fichiers et de tokens déjà présents dans un lot."""
        used_tokens: int = 0
        used_files: int = 0
        for fname in sorted(os.listdir(folder_path)):
            if not fname.lower().endswith(".txt"):
                continue
            used_files += 1
            try:
                with open(
                    os.path.join(folder_path, fname),
                    "r",
                    encoding="utf-8",
                    errors="ignore",
                ) as f_in:
                    used_tokens += estimate_tokens(f_in.read())
            except OSError:
                continue
        return used_tokens, used_files

    def add_block(self, block: str, anon_header_path: str) -> None:
        """Ajoute un bloc anonymisé et applique le double plafond tokens/fichiers."""
        block_bytes: int = len(block.encode("utf-8"))
        block_tokens: int = estimate_tokens(block)
        max_tokens: int = int(getattr(self.config, "max_batch_tokens", 60000))
        if self.current_chunk and self.current_tokens + block_tokens > max_tokens:
            self.flush()
        if self._folder_limit_reached(
            self.current_folder_tokens,
            self.current_folder_files,
            extra_tokens=block_tokens,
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
        DocumentTextUtils.atomic_write_text(out_file, "".join(self.current_chunk))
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
        if self._folder_limit_reached(
            self.current_folder_tokens, self.current_folder_files
        ):
            self.current_folder_num += 1
            self.current_folder_tokens = 0
            self.current_folder_files = 0
        self.audit.file_idx += 1
        self.current_chunk.clear()
        self.current_chunk_keys.clear()
        self.current_size = 0
        self.current_tokens = 0

    def compute_batch_summary(self) -> Dict[str, object]:
        """Calcule les statistiques globales des dossiers batch_XX sur disque."""
        res_dir: str = self.config.results_dir
        folders: List[str] = []
        if res_dir and os.path.isdir(res_dir):
            folders = [
                os.path.join(res_dir, d)
                for d in sorted(os.listdir(res_dir))
                if d.startswith("batch_") and os.path.isdir(os.path.join(res_dir, d))
            ]
        tot_folders: int = len(folders)
        tot_files: int = 0
        tot_tokens: int = 0
        for folder in folders:
            f_toks, f_cnt = self._measure_folder_usage(folder)
            tot_files += f_cnt
            tot_tokens += f_toks
        avg_files: float = round(tot_files / tot_folders, 1) if tot_folders else 0.0
        avg_tokens: int = int(round(tot_tokens / tot_folders)) if tot_folders else 0
        req_files: int = int(getattr(self.config, "files_per_folder", 10))
        fragmented: bool = bool(
            req_files > 1 and tot_folders > 1 and avg_files < (req_files * 0.75)
        )
        return {
            "folders": tot_folders,
            "files": tot_files,
            "avg_files": avg_files,
            "avg_tokens": avg_tokens,
            "requested_files": req_files,
            "fragmented": fragmented,
        }
