from pathlib import Path
import sqlite3
import zipfile

from deck_maker.anki import build_deck, build_deck_from_notes, deterministic_guid
from deck_maker.candidates import Candidate
from deck_maker.note_types import NOTE_TYPES


def test_guid_is_deterministic() -> None:
    candidate = _candidate()

    assert deterministic_guid(candidate) == deterministic_guid(candidate)


def test_build_deck_smoke(tmp_path: Path) -> None:
    output = build_deck([_candidate()], "Test Deck", tmp_path / "deck.apkg")

    assert output.exists()
    assert output.stat().st_size > 0


def test_build_deck_uses_vocab_v2_fields(tmp_path: Path) -> None:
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
        "Example — https://youtu.be/example",
    ]


def test_build_deck_from_notes_cloze_smoke(tmp_path: Path) -> None:
    cloze = NOTE_TYPES["cloze"]
    output = build_deck_from_notes(
        [{"Text": "The capital of France is {{c1::Paris}}.", "Extra": "geography", "Source": ""}],
        "Cloze Deck",
        tmp_path / "cloze.apkg",
        cloze,
    )

    assert output.exists()
    collection = tmp_path / "collection.anki2"
    with zipfile.ZipFile(output) as package:
        package.extract("collection.anki2", tmp_path)

    connection = sqlite3.connect(collection)
    try:
        fields = connection.execute("select flds from notes").fetchone()[0].split("\x1f")
    finally:
        connection.close()

    assert fields[0] == "The capital of France is {{c1::Paris}}."


def _candidate() -> Candidate:
    return Candidate(
        expression="pay off",
        meaning="성과를 내다",
        meaning_target="to produce a good result",
        example="The work paid off.",
        source_url="https://youtu.be/example",
        source_title="Example",
    )
