from pathlib import Path
import sqlite3
import zipfile

from deck_maker.anki import build_deck, deterministic_guid
from deck_maker.candidates import Candidate


def test_guid_is_deterministic() -> None:
    candidate = _candidate()

    assert deterministic_guid(candidate) == deterministic_guid(candidate)


def test_build_deck_smoke(tmp_path: Path) -> None:
    output = build_deck([_candidate()], "Test Deck", tmp_path / "deck.apkg")

    assert output.exists()
    assert output.stat().st_size > 0


def test_build_deck_uses_four_card_fields(tmp_path: Path) -> None:
    output = build_deck([_candidate()], "Test Deck", tmp_path / "deck.apkg")
    collection = tmp_path / "collection.anki2"
    with zipfile.ZipFile(output) as package:
        package.extract("collection.anki2", tmp_path)

    connection = sqlite3.connect(collection)
    try:
        fields = connection.execute("select flds from notes").fetchone()[0].split("\x1f")
    finally:
        connection.close()

    assert fields == [
        "pay off",
        "성과를 내다",
        "to produce a good result",
        "The work paid off.",
    ]


def _candidate() -> Candidate:
    return Candidate(
        expression="pay off",
        meaning_ko="성과를 내다",
        meaning_en="to produce a good result",
        example_from_subtitle="The work paid off.",
        source_url="https://youtu.be/example",
        source_title="Example",
        timestamp_start="00:00:01.000",
        timestamp_end="00:00:03.000",
        confidence=0.9,
    )
