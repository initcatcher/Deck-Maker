from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .paths import home_dir


def config_path() -> Path:
    return home_dir() / "config.json"


def load_config() -> dict[str, Any]:
    path = config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def save_config(updates: dict[str, Any]) -> dict[str, Any]:
    config = load_config()
    for key, value in updates.items():
        if value:
            config[key] = value

    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return config
