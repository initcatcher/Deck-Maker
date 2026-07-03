from __future__ import annotations

import json
from pathlib import Path

import pytest

from deck_maker import config as config_module


def test_config_path_respects_deck_maker_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    assert config_module.config_path() == tmp_path / "config.json"


def test_load_config_missing_file_returns_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    assert config_module.load_config() == {}


def test_load_config_corrupt_file_returns_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    path = config_module.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not valid json", encoding="utf-8")

    assert config_module.load_config() == {}


def test_load_config_non_dict_json_returns_empty(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    path = config_module.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("[1, 2, 3]", encoding="utf-8")

    assert config_module.load_config() == {}


def test_save_config_merges_non_empty_values_and_persists(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    first = config_module.save_config({"default_deck": "English", "native_lang": ""})
    assert first == {"default_deck": "English"}

    second = config_module.save_config({"target_lang": "Chinese", "default_deck": ""})
    assert second == {"default_deck": "English", "target_lang": "Chinese"}

    on_disk = json.loads(config_module.config_path().read_text(encoding="utf-8"))
    assert on_disk == second
    assert config_module.load_config() == second
