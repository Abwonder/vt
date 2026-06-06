import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
import threading

import pandas as pd
import requests

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover
    tqdm = None


class HashProcessor:
    def __init__(self, api_keys: List[str], processed_dir: str = "processed_inputs", logger: logging.Logger = None, progress_callback: Optional[Callable[[int, int], None]] = None):
        self.logger = logger or logging.getLogger(__name__)
        unique_keys = []
        seen = set()
        for key in api_keys or []:
            if key and key not in seen:
                seen.add(key)
                unique_keys.append(key)
        self.api_keys = unique_keys
        if len(self.api_keys) != len(api_keys or []):
            self.logger.warning(
                "Duplicate or empty API keys were removed; using %s unique keys.",
                len(self.api_keys),
            )
        self.processed_dir = processed_dir
        self.progress_callback = progress_callback
        self.key_status = {
            key: {"last_reset": datetime.now(), "requests": 0, "rate_limited": False}
            for key in self.api_keys
        }
        self.total_hashes = 0
        self.total_processed = 0
        self.total_errors = 0
        self.max_retries = 5
        # track per-hash timings for UI summaries
        self._times_lock = threading.Lock()
        self.times: List[float] = []

    def get_available_key(self) -> str:
        if not self.api_keys:
            raise RuntimeError("No VirusTotal API keys available")
        while True:
            for key in self.api_keys:
                status = self.key_status[key]
                if (datetime.now() - status["last_reset"]) >= timedelta(minutes=1):
                    status.update({"requests": 0, "last_reset": datetime.now(), "rate_limited": False})
                if not status["rate_limited"] and status["requests"] < 4:
                    status["requests"] += 1
                    return key
            time.sleep(1)

    def update_key_usage(self, key: str, success: bool = True):
        if key in self.key_status and not success:
            self.key_status[key]["rate_limited"] = True

    def get_hash_info(self, file_hash: str) -> Dict[str, str]:
        attempts = 0
        last_error = None
        while attempts <= self.max_retries:
            api_key = self.get_available_key()
            start = time.time()
            try:
                response = requests.get(
                    f"https://www.virustotal.com/api/v3/files/{file_hash}",
                    headers={"x-apikey": api_key, "Accept": "application/json"},
                    timeout=30,
                )
                if response.status_code == 429:
                    self.logger.warning(
                        "VirusTotal rate limit hit for key %s while checking %s; retrying (%s/%s)",
                        api_key,
                        file_hash,
                        attempts + 1,
                        self.max_retries,
                    )
                    self.update_key_usage(api_key, success=False)
                    attempts += 1
                    time.sleep(1)
                    continue
                response.raise_for_status()
                data = response.json().get("data", {})
                attributes = data.get("attributes", {})
                sha256 = attributes.get("sha256", file_hash)
                name = attributes.get("meaningful_name") or (
                    attributes.get("names", [""])[0] if attributes.get("names") else ""
                )
                size = attributes.get("size", "")
                reference = (
                    f"https://www.virustotal.com/gui/file/{sha256}" if sha256 != file_hash else ""
                )
                elapsed = time.time() - start
                try:
                    with self._times_lock:
                        self.times.append(elapsed)
                except Exception:
                    pass
                return {
                    "hash": file_hash,
                    "SHA-256": sha256,
                    "NAME": name,
                    "SIZE": size,
                    "REFERENCE": reference,
                    "error": "",
                }
            except requests.RequestException as exc:
                last_error = exc
                if isinstance(exc, requests.HTTPError) and exc.response is not None and exc.response.status_code == 429:
                    self.update_key_usage(api_key, success=False)
                    attempts += 1
                    time.sleep(1)
                    continue
                if attempts < self.max_retries:
                    attempts += 1
                    time.sleep(1)
                    continue
                self.total_errors += 1
                elapsed = time.time() - start
                try:
                    with self._times_lock:
                        self.times.append(elapsed)
                except Exception:
                    pass
                return {
                    "hash": file_hash,
                    "SHA-256": "ERROR",
                    "NAME": "ERROR",
                    "SIZE": "ERROR",
                    "REFERENCE": "ERROR",
                    "error": str(last_error or exc),
                }
            except Exception as exc:
                last_error = exc
                if attempts < self.max_retries:
                    attempts += 1
                    time.sleep(1)
                    continue
                self.total_errors += 1
                elapsed = time.time() - start
                try:
                    with self._times_lock:
                        self.times.append(elapsed)
                except Exception:
                    pass
                return {
                    "hash": file_hash,
                    "SHA-256": "ERROR",
                    "NAME": "ERROR",
                    "SIZE": "ERROR",
                    "REFERENCE": "ERROR",
                    "error": str(last_error or exc),
                }
        self.total_errors += 1
        return {
            "hash": file_hash,
            "SHA-256": "ERROR",
            "NAME": "ERROR",
            "SIZE": "ERROR",
            "REFERENCE": "ERROR",
            "error": str(last_error) if last_error is not None else "Unknown error",
        }

    def process_hash_file(self, file_path: str):
        self.logger.info(f"Processing hash file: {file_path}")
        try:
            df = pd.read_excel(file_path)
            df.columns = [str(col).lower() for col in df.columns]
            if df.empty or "hash" not in df.columns:
                self.logger.warning("Skipping file because no hash column was found: %s", file_path)
                return

            valid_hashes = [str(h).strip() for h in df["hash"] if not pd.isna(h) and str(h).strip()]
            results: List[Dict[str, str]] = []

            with ThreadPoolExecutor(max_workers=max(1, len(self.api_keys))) as executor:
                future_to_hash = {
                    executor.submit(self.get_hash_info, file_hash): file_hash
                    for file_hash in valid_hashes
                }
                iterator = as_completed(future_to_hash)
                if tqdm is not None:
                    iterator = tqdm(
                        iterator,
                        total=len(valid_hashes),
                        desc="Checking hashes",
                        unit="hash",
                        leave=False,
                    )
                for future in iterator:
                    results.append(future.result())
                    self.total_processed += 1
                    # notify progress if callback provided
                    try:
                        if self.progress_callback:
                            self.progress_callback(self.total_processed, self.total_hashes)
                    except Exception:
                        pass

            output_df = pd.DataFrame(results)
            output_df.to_excel(file_path, index=False)
            success_count = len([r for r in results if r.get("error") == ""])
            error_count = len(results) - success_count
            self.logger.info(
                "Completed %s (success: %s, errors: %s)", file_path, success_count, error_count
            )
        except Exception as exc:
            self.logger.error("Failed to process hash file %s: %s", file_path, exc)
            self.total_errors += 1

    def find_hash_files(self) -> List[str]:
        if not os.path.isdir(self.processed_dir):
            self.logger.warning("Processed directory not found: %s", self.processed_dir)
            return []
        return sorted(
            os.path.join(self.processed_dir, filename)
            for filename in os.listdir(self.processed_dir)
            if filename.lower().endswith((".xlsx", ".xls")) and "hash" in filename.lower()
        )

    def count_hashes(self) -> int:
        total = 0
        for file_path in self.find_hash_files():
            try:
                df = pd.read_excel(file_path)
            except Exception:
                continue
            if "hash" in [str(col).lower() for col in df.columns]:
                total += df["hash"].dropna().astype(str).str.strip().ne("").sum()
        return int(total)

    def process_all_hash_files(self):
        self.logger.info("Starting hash processing in %s", self.processed_dir)
        hash_files = self.find_hash_files()
        if not hash_files:
            self.logger.info("No hash files found to process.")
            return

        # ensure total_hashes is set (avoid double-counting if caller already provided it)
        if not self.total_hashes:
            try:
                self.total_hashes = int(self.count_hashes())
            except Exception:
                self.total_hashes = 0

        for file_path in hash_files:
            self.process_hash_file(file_path)

        self.logger.info("Hash processing complete: %s files processed", len(hash_files))
        self.logger.info(
            "Stats: total_hashes=%s, total_processed=%s, total_errors=%s",
            self.total_hashes,
            self.total_processed,
            self.total_errors,
        )
