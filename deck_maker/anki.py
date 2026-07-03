from __future__ import annotations

import hashlib
from pathlib import Path

import genanki

from .candidates import Candidate
from .text import normalize_key


MODEL_ID = 2070307184
MODEL_NAME = "Deck Maker Vocabulary"


def build_deck(candidates: list[Candidate], deck_name: str, output_path: Path) -> Path:
    if not candidates:
        raise ValueError("No approved candidates to export")

    model = _model()
    deck = genanki.Deck(_stable_int(deck_name), deck_name)
    for candidate in candidates:
        deck.add_note(_note(model, candidate))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck).write_to_file(str(output_path))
    return output_path


def deterministic_guid(candidate: Candidate) -> str:
    return genanki.guid_for(
        candidate.source_url,
        normalize_key(candidate.expression),
        normalize_key(candidate.example_from_subtitle),
    )


def _note(model: genanki.Model, candidate: Candidate) -> genanki.Note:
    note = genanki.Note(
        model=model,
        fields=[
            candidate.expression,
            candidate.meaning_ko,
            candidate.meaning_en,
            candidate.example_from_subtitle,
        ],
        tags=["deck-maker"],
    )
    note.guid = deterministic_guid(candidate)
    return note


def _model() -> genanki.Model:
    return genanki.Model(
        MODEL_ID,
        MODEL_NAME,
        fields=[
            {"name": "Expression"},
            {"name": "MeaningKorean"},
            {"name": "MeaningEnglish"},
            {"name": "ExampleFromSubtitle"},
        ],
        templates=[
            {
                "name": "Expression",
                "qfmt": "<h2>{{Expression}}</h2>",
                "afmt": "{{FrontSide}}<hr><p><b>KO</b>: {{MeaningKorean}}</p><p><b>EN</b>: {{MeaningEnglish}}</p><p><b>Example</b>: {{ExampleFromSubtitle}}</p>",
            }
        ],
        css="""
.card { font-family: -apple-system, BlinkMacSystemFont, sans-serif; font-size: 20px; text-align: left; color: #111; background: #fff; }
h2 { font-size: 28px; margin-bottom: 16px; }
""",
    )


def _stable_int(value: str) -> int:
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)
