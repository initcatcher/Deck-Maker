import json
from pathlib import Path

import pytest

from deck_maker.candidates import Candidate, load_candidates, remove_duplicates


def test_load_candidates_uses_new_field_names(tmp_path: Path) -> None:
    path = tmp_path / "candidates.json"
    path.write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "expression": "pay off",
                        "meaning": "성과를 내다",
                        "meaning_target": "to produce a good result",
                        "example": "The work paid off.",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    candidates = load_candidates(path, source_url="https://youtu.be/x", source_title="Title")

    assert candidates[0].source_url == "https://youtu.be/x"
    assert candidates[0].meaning == "성과를 내다"
    assert candidates[0].meaning_target == "to produce a good result"
    assert candidates[0].example == "The work paid off."


def test_from_dict_maps_legacy_alias_keys() -> None:
    candidate = Candidate.from_dict(
        {
            "expression": "pay off",
            "meaning_ko": "성과를 내다",
            "meaning_en": "to produce a good result",
            "example_from_subtitle": "The work paid off.",
        }
    )

    assert candidate.meaning == "성과를 내다"
    assert candidate.meaning_target == "to produce a good result"
    assert candidate.example == "The work paid off."


def test_from_dict_prefers_new_key_over_alias() -> None:
    candidate = Candidate.from_dict(
        {
            "expression": "pay off",
            "meaning": "new meaning",
            "meaning_ko": "old meaning",
            "example": "new example",
            "example_from_subtitle": "old example",
        }
    )

    assert candidate.meaning == "new meaning"
    assert candidate.example == "new example"


def test_from_dict_requires_expression_meaning_example() -> None:
    with pytest.raises(ValueError):
        Candidate.from_dict({"expression": "x"})


def test_remove_duplicates_uses_expression_and_example() -> None:
    first = load_candidates(
        Path(__file__).parent / "fixtures" / "dupes.json",
        source_url="url",
    )

    assert len(remove_duplicates(first)) == 1
