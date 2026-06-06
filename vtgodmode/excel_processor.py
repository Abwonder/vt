import os
import re
import tkinter as tk
from tkinter import filedialog
from dataclasses import dataclass
from typing import Dict, List, Optional

import pandas as pd


@dataclass
class ProcessedFile:
    path: str
    indicator_type: str
    sheet_name: str


class ExcelPreprocessor:
    def __init__(self, output_dir: str = "processed_inputs", use_gui: bool = True):
        """Create a preprocessor.

        If `use_gui` is False the Tk root is not created so this can run
        in headless/server environments (e.g. Streamlit / Spaces).
        """
        self.output_dir = output_dir
        self._use_gui = use_gui
        self.root = None
        if self._use_gui:
            try:
                self.root = tk.Tk()
                self.root.withdraw()
            except Exception:
                # Running in headless environment; proceed without GUI
                self.root = None

    def select_files(self, initialdir: Optional[str] = None) -> List[str]:
        """Prompt the user to pick files. If `initialdir` is None, first prompt for a
        folder and then show a file-selection dialog rooted at that folder so the
        user can pick which files to process."""
        start_dir = initialdir
        if start_dir is None:
            start_dir = filedialog.askdirectory(title="Select Folder Containing Excel Files")
            if not start_dir:
                # user cancelled folder selection; fall back to standard file picker
                file_paths = filedialog.askopenfilenames(
                    title="Select Excel Files",
                    filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
                )
                return list(file_paths)

        file_paths = filedialog.askopenfilenames(
            title="Select Excel Files",
            initialdir=start_dir,
            filetypes=[("Excel files", "*.xlsx *.xls"), ("All files", "*.*")],
        )
        return list(file_paths)

    def select_directory(self) -> Optional[str]:
        directory_path = filedialog.askdirectory(title="Select Folder Containing Excel Files")
        return directory_path if directory_path else None

    def select_file(self) -> Optional[str]:
        file_paths = self.select_files()
        return file_paths[0] if file_paths else None

    @staticmethod
    def find_input_files(input_dir: str) -> List[str]:
        if not os.path.isdir(input_dir):
            return []
        return sorted(
            os.path.join(input_dir, filename)
            for filename in os.listdir(input_dir)
            if filename.lower().endswith((".xlsx", ".xls"))
        )

    def detect_columns(self, df: pd.DataFrame) -> Dict[str, List[str]]:
        columns = {"hash": [], "ip": [], "domain": []}

        for col in df.columns:
            col_str = str(col).lower()
            if any(term in col_str for term in ["sha1", "sha256", "sha-1", "sha-256", "md5", "hash"]):
                columns["hash"].append(col)
            if any(term in col_str for term in ["ip", "ipaddr", "ip_address", "ip address"]):
                columns["ip"].append(col)
            if any(term in col_str for term in ["domain", "url", "hostname", "host"]):
                columns["domain"].append(col)

        return columns

    @staticmethod
    def clean_domain(value: str) -> str:
        if pd.isna(value):
            return value
        value = str(value).strip()
        value = re.sub(r"^https?://(www\.)?", "", value)
        value = value.split(":")[0].split("/")[0]
        return value.lower()

    def process_sheet(
        self, df: pd.DataFrame, sheet_name: str, base_name: str, output_dir: str
    ) -> List[ProcessedFile]:
        detected_columns = self.detect_columns(df)
        processed_files: List[ProcessedFile] = []

        for indicator_type, cols in detected_columns.items():
            if not cols:
                continue

            result_df = pd.DataFrame()
            if indicator_type == "domain":
                combined = pd.Series(dtype=str)
                for col in cols:
                    cleaned = df[col].apply(self.clean_domain)
                    combined = pd.concat([combined, cleaned], ignore_index=True)
                result_df["domain"] = combined
            else:
                combined = pd.Series(dtype=str)
                for col in cols:
                    combined = pd.concat([combined, df[col]], ignore_index=True)
                result_df[indicator_type] = combined

            result_df = result_df.dropna(subset=[indicator_type])
            result_df = result_df[result_df[indicator_type] != ""]

            if not result_df.empty:
                output_path = os.path.join(output_dir, f"{base_name}_{sheet_name}_{indicator_type}.xlsx")
                result_df.to_excel(output_path, index=False)
                processed_files.append(ProcessedFile(output_path, indicator_type, sheet_name))

        return processed_files

    def process_file(self, file_path: str) -> List[ProcessedFile]:
        if not os.path.isfile(file_path):
            return []

        os.makedirs(self.output_dir, exist_ok=True)
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        sheets = pd.read_excel(file_path, sheet_name=None)
        all_processed_files: List[ProcessedFile] = []

        for sheet_name, df in sheets.items():
            safe_sheet_name = re.sub(r"[^\w\-_]", "_", sheet_name)
            processed = self.process_sheet(df, safe_sheet_name, base_name, self.output_dir)
            all_processed_files.extend(processed)

        return all_processed_files

    def process_files(self, file_paths: List[str]) -> List[ProcessedFile]:
        processed_files: List[ProcessedFile] = []
        for file_path in file_paths:
            processed_files.extend(self.process_file(file_path))
        return processed_files

    def process_directory(self, input_dir: str) -> List[ProcessedFile]:
        file_paths = self.find_input_files(input_dir)
        return self.process_files(file_paths)
