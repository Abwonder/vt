import os
import re
from pathlib import Path
from typing import Dict, List, Optional
import logging

import pandas as pd

NEW_SHEETS = ["hash", "name", "ext", "size"]


class CompleteProcessor:
    def __init__(self, processed_dir: str = "processed_inputs", output_dir: str = "complete_files", logger: logging.Logger = None):
        self.processed_dir = processed_dir
        self.output_dir = output_dir
        self.logger = logger or logging.getLogger(__name__)
        os.makedirs(self.output_dir, exist_ok=True)

    @staticmethod
    def find_column(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
        normalized = {str(col).strip().lower(): col for col in df.columns}
        for candidate in candidates:
            if candidate in normalized:
                return normalized[candidate]
        return None

    @staticmethod
    def is_placeholder(value: object) -> bool:
        if pd.isna(value):
            return True
        text = str(value).strip().lower()
        if not text:
            return True
        placeholders = {"", "null", "none", "nan", "n/a", "na", "link", "[null]", "[link]", "[none]"}
        return text in placeholders

    @staticmethod
    def clean_size(value: object) -> Optional[str]:
        if CompleteProcessor.is_placeholder(value):
            return None
        text = str(value).strip()
        cleaned = re.sub(r"[,\s]+", "", text)
        if CompleteProcessor.is_placeholder(cleaned):
            return None
        return cleaned if cleaned else None

    @staticmethod
    def normalize_name(value: object) -> Optional[str]:
        if CompleteProcessor.is_placeholder(value):
            return None
        text = str(value).strip()
        cleaned = re.sub(r"^\[|\]$", "", text).strip()
        if CompleteProcessor.is_placeholder(cleaned):
            return None
        normalized = Path(cleaned).stem
        if CompleteProcessor.is_placeholder(normalized):
            return None
        return normalized

    @staticmethod
    def normalize_ext(value: object) -> Optional[str]:
        if CompleteProcessor.is_placeholder(value):
            return None
        text = str(value).strip()
        suffix = Path(text).suffix.lstrip('.')
        if not suffix:
            return None
        normalized = suffix.lower().strip()
        if CompleteProcessor.is_placeholder(normalized):
            return None
        return normalized

    def build_summary_sheets(self, df: pd.DataFrame) -> Dict[str, pd.DataFrame]:
        hash_col = self.find_column(df, ["sha-256", "sha256", "sha-1", "sha1", "hash"])
        name_col = self.find_column(df, ["name", "filename", "file name"])
        size_col = self.find_column(df, ["size", "filesize", "file size"])

        hash_values: List[str] = []
        name_values: List[str] = []
        ext_values: List[str] = []
        size_values: List[str] = []

        if hash_col is not None:
            hash_values = [
                str(value).strip()
                for value in df[hash_col]
                if not pd.isna(value) and str(value).strip()
            ]

        if name_col is not None:
            for value in df[name_col]:
                stem = self.normalize_name(value)
                ext = self.normalize_ext(value)
                if stem:
                    name_values.append(stem)
                if ext:
                    ext_values.append(ext)

        if size_col is not None:
            size_values = [self.clean_size(value) for value in df[size_col] if not pd.isna(value)]
            size_values = [value for value in size_values if value]

        summary = {
            "hash": pd.DataFrame(sorted(set(hash_values)), columns=["SHA-256"]),
            "name": pd.DataFrame(sorted(set(name_values)), columns=["NAME"]),
            "ext": pd.DataFrame(sorted(set(ext_values)), columns=["EXT"]),
            "size": pd.DataFrame(sorted(set(size_values)), columns=["SIZE"]),
        }

        for key, frame in summary.items():
            if not frame.empty:
                frame = frame.dropna(how="all")
                frame = frame[frame.iloc[:, 0].astype(str).str.strip() != ""]
                summary[key] = frame.reset_index(drop=True)

        return summary

    @staticmethod
    def find_processed_excel_files(processed_dir: str) -> List[str]:
        if not os.path.isdir(processed_dir):
            return []
        return sorted(
            os.path.join(processed_dir, filename)
            for filename in os.listdir(processed_dir)
            if filename.lower().endswith((".xlsx", ".xls"))
        )

    def process_file(self, file_path: str) -> Optional[str]:
        try:
            sheets = pd.read_excel(file_path, sheet_name=None, dtype=str)
        except Exception as exc:
            self.logger.error("Unable to read %s: %s", file_path, exc)
            return None

        sheet_dfs = {
            name: df for name, df in sheets.items() if name.lower() not in NEW_SHEETS
        }
        merged_df = pd.concat(sheet_dfs.values(), ignore_index=True, sort=False) if sheet_dfs else pd.DataFrame()
        summary_sheets = self.build_summary_sheets(merged_df)

        output_path = os.path.join(self.output_dir, Path(file_path).name)
        try:
            with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
                for sheet_name, df in sheet_dfs.items():
                    df.to_excel(writer, sheet_name=sheet_name[:31], index=False)
                for summary_name, summary_df in summary_sheets.items():
                    summary_df.to_excel(writer, sheet_name=summary_name[:31], index=False)
        except Exception as exc:
            self.logger.error("Unable to write %s: %s", output_path, exc)
            return None

        self.logger.info("Created complete file: %s", output_path)
        return output_path

    def process_all(self) -> List[str]:
        processed_files = self.find_processed_excel_files(self.processed_dir)
        if not processed_files:
            self.logger.warning("No Excel files found in %s", self.processed_dir)
            return []

        completed: List[str] = []
        for file_path in processed_files:
            output_path = self.process_file(file_path)
            if output_path:
                completed.append(output_path)

        self.logger.info("Completed %s files", len(completed))
        return completed
