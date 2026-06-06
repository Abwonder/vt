import json
from pathlib import Path

from vtgodmode.config import load_config, DEFAULT_CONFIG


def test_load_config_default():
    config = load_config("nonexistent-config.json")
    assert config["processed_dir"] == DEFAULT_CONFIG["processed_dir"]
    assert config["complete_dir"] == DEFAULT_CONFIG["complete_dir"]
    assert config["log_file"] == DEFAULT_CONFIG["log_file"]


def test_load_config_override(tmp_path: Path):
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps({"processed_dir": "custom_processed", "api_keys": ["key"]}))

    config = load_config(str(config_path))
    assert config["processed_dir"] == "custom_processed"
    assert config["api_keys"] == ["key"]
