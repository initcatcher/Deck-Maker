from __future__ import annotations

import hashlib
from pathlib import Path

import genanki

from .candidates import Candidate, candidate_to_vocab_fields
from .note_types import NOTE_TYPES, NoteType
from .text import normalize_key

# Legacy v1 model. Kept only so old code/tests that reference it keep working;
# new decks are built with the `vocab` v2 model from note_types.py.
MODEL_ID = 2070307184
MODEL_NAME = "Deck Maker Vocabulary"


def build_deck(candidates: list[Candidate], deck_name: str, output_path: Path) -> Path:
    """Compat helper: build a deck of `vocab` (v2 model) notes from Candidates."""
    if not candidates:
        raise ValueError("No approved candidates to export")

    notes = [candidate_to_vocab_fields(candidate) for candidate in candidates]
    return build_deck_from_notes(notes, deck_name, output_path, NOTE_TYPES["vocab"])


def build_deck_from_notes(
    notes: list[dict[str, str]],
    deck_name: str,
    output_path: Path,
    note_type: NoteType,
) -> Path:
    if not notes:
        raise ValueError("No notes to export")

    model = _model(note_type)
    deck = genanki.Deck(_stable_int(deck_name), deck_name)
    for fields in notes:
        note = genanki.Note(
            model=model,
            fields=[fields.get(name, "") for name in note_type.fields],
            tags=["deck-maker"],
        )
        note.guid = genanki.guid_for(
            normalize_key(fields.get(note_type.dedup_field, "")),
            deck_name,
        )
        deck.add_note(note)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck).write_to_file(str(output_path))
    return output_path


def deterministic_guid(candidate: Candidate) -> str:
    return genanki.guid_for(
        candidate.source_url,
        normalize_key(candidate.expression),
        normalize_key(candidate.example),
    )


def _model(note_type: NoteType) -> genanki.Model:
    model_type = genanki.Model.CLOZE if note_type.is_cloze else genanki.Model.FRONT_BACK
    return genanki.Model(
        note_type.model_id,
        note_type.model_name,
        fields=[{"name": name} for name in note_type.fields],
        templates=[
            {"name": template["name"], "qfmt": template["qfmt"], "afmt": template["afmt"]}
            for template in note_type.card_templates
        ],
        css=note_type.css,
        model_type=model_type,
    )


def _stable_int(value: str) -> int:
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()
    return int(digest[:8], 16)
