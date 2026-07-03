import json
from pathlib import Path

from deck_maker.candidates import load_candidates, remove_duplicates


def test_load_candidates_validates_and_defaults(tmp_path: Path) -> None:
    path = tmp_path / "candidates.json"
    path.write_text(
        json.dumps(
            {
                "candidates": [
                    {
                        "expression": "pay off",
                        "meaning_ko": "성과를 내다",
                        "meaning_en": "to produce a good result",
                        "example_from_subtitle": "The work paid off.",
                        "tags": "idiom,verb",
                        "confidence": "0.8",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    candidates = load_candidates(path, source_url="https://youtu.be/x", source_title="Title")

    assert candidates[0].source_url == "https://youtu.be/x"
    assert candidates[0].tags == ["idiom", "verb"]
    assert candidates[0].confidence == 0.8


def test_remove_duplicates_uses_expression_and_sentence() -> None:
    first = load_candidates(
        Path(__file__).parent / "fixtures" / "dupes.json",
        source_url="url",
    )

    assert len(remove_duplicates(first)) == 1
