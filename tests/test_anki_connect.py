from __future__ import annotations

from typing import Any

from deck_maker.anki_connect import sync_candidates_to_anki, sync_notes
from deck_maker.candidates import Candidate
from deck_maker.note_types import NOTE_TYPES


class FakeAnkiClient:
    def __init__(
        self,
        model_name: str,
        model_exists: bool = False,
        existing_value: str | None = None,
        dedup_field: str = "Expression",
    ) -> None:
        self.model_name = model_name
        self.model_exists = model_exists
        self.existing_value = existing_value
        self.dedup_field = dedup_field
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
        params = params or {}
        self.calls.append((action, params))
        if action == "modelNames":
            return [self.model_name] if self.model_exists else []
        if action == "findNotes":
            return [123] if self.existing_value else []
        if action == "notesInfo":
            return [
                {
                    "noteId": 123,
                    "fields": {self.dedup_field: {"value": self.existing_value}},
                }
            ]
        if action == "addNote":
            return 456
        return None


def test_sync_candidates_to_anki_adds_missing_note_and_creates_model() -> None:
    vocab = NOTE_TYPES["vocab"]
    client = FakeAnkiClient(vocab.model_name, model_exists=False)

    result = sync_candidates_to_anki([_candidate()], "English", client=client)

    assert result.added == 1
    assert result.updated == 0
    actions = [action for action, _ in client.calls]
    assert actions == ["createDeck", "modelNames", "createModel", "findNotes", "addNote"]

    create_params = client.calls[2][1]
    assert create_params["modelName"] == vocab.model_name
    assert "isCloze" not in create_params

    add_params = client.calls[-1][1]
    assert add_params["note"]["deckName"] == "English"
    assert add_params["note"]["fields"] == {
        "Expression": "pay off",
        "Meaning": "성과를 내다",
        "MeaningTarget": "to produce a good result",
        "Example": "The work paid off.",
        "Source": "Example — https://youtu.be/example",
    }


def test_sync_candidates_to_anki_updates_existing_expression() -> None:
    vocab = NOTE_TYPES["vocab"]
    client = FakeAnkiClient(vocab.model_name, model_exists=True, existing_value="Pay Off")

    result = sync_candidates_to_anki([_candidate()], "English", client=client)

    assert result.added == 0
    assert result.updated == 1
    actions = [action for action, _ in client.calls]
    assert actions == ["createDeck", "modelNames", "findNotes", "notesInfo", "updateNoteFields"]
    update_params = client.calls[-1][1]
    assert update_params["note"]["id"] == 123
    assert update_params["note"]["fields"]["Expression"] == "pay off"


def test_sync_notes_basic_creates_non_cloze_model() -> None:
    basic = NOTE_TYPES["basic"]
    client = FakeAnkiClient(basic.model_name, model_exists=False, dedup_field="Front")

    result = sync_notes(
        [{"Front": "What is 2+2?", "Back": "4", "Source": ""}],
        "General",
        basic,
        client=client,
    )

    assert result.added == 1
    create_params = next(params for action, params in client.calls if action == "createModel")
    assert "isCloze" not in create_params


def test_sync_notes_cloze_creates_cloze_model() -> None:
    cloze = NOTE_TYPES["cloze"]
    client = FakeAnkiClient(cloze.model_name, model_exists=False, dedup_field="Text")

    result = sync_notes(
        [{"Text": "{{c1::pop_back()}} removes the last element.", "Extra": "", "Source": ""}],
        "CPP",
        cloze,
        client=client,
    )

    assert result.added == 1
    create_params = next(params for action, params in client.calls if action == "createModel")
    assert create_params["isCloze"] is True


def _candidate() -> Candidate:
    return Candidate(
        expression="pay off",
        meaning="성과를 내다",
        meaning_target="to produce a good result",
        example="The work paid off.",
        source_url="https://youtu.be/example",
        source_title="Example",
    )
