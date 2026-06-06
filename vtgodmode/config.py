import json
import os
from typing import Any, Dict

DEFAULT_CONFIG: Dict[str, Any] = {
    "api_keys": [],
    "indicator_type": "hash",
    "output_dir": "vt_results",
    "processed_dir": "processed_inputs",
    "complete_dir": "complete_files",
    "raw_dir": "",
    "log_file": "pipeline.log",
}


def load_config(path: str = "config.json") -> Dict[str, Any]:
    config = DEFAULT_CONFIG.copy()
    if not os.path.exists(path):
        return config

    try:
        with open(path, "r", encoding="utf-8") as handle:
            loaded = json.load(handle)
        if isinstance(loaded, dict):
            config.update(loaded)
    except Exception:
        pass

    return config
