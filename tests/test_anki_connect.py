from __future__ import annotations

from typing import Any

from deck_maker.anki import MODEL_NAME
from deck_maker.anki_connect import sync_candidates_to_anki
from deck_maker.candidates import Candidate


class FakeAnkiClient:
    def __init__(self, model_exists: bool = False, existing_expression: str | None = None) -> None:
        self.model_exists = model_exists
        self.existing_expression = existing_expression
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
        params = params or {}
        self.calls.append((action, params))
        if action == "modelNames":
            return [MODEL_NAME] if self.model_exists else []
        if action == "findNotes":
            return [123] if self.existing_expression else []
        if action == "notesInfo":
            return [
                {
                    "noteId": 123,
                    "fields": {
                        "Expression": {
                            "value": self.existing_expression,
                        }
                    },
                }
            ]
        if action == "addNote":
            return 456
        return None


def test_sync_adds_missing_note_and_creates_model() -> None:
    client = FakeAnkiClient(model_exists=False)

    result = sync_candidates_to_anki([_candidate()], "English", client=client)

    assert result.added == 1
    assert result.updated == 0
    actions = [action for action, _ in client.calls]
    assert actions == ["createDeck", "modelNames", "createModel", "findNotes", "addNote"]
    add_params = client.calls[-1][1]
    assert add_params["note"]["deckName"] == "English"
    assert add_params["note"]["fields"] == {
        "Expression": "pay off",
        "MeaningKorean": "성과를 내다",
        "MeaningEnglish": "to produce a good result",
        "ExampleFromSubtitle": "The work paid off.",
    }


def test_sync_updates_existing_expression() -> None:
    client = FakeAnkiClient(model_exists=True, existing_expression="Pay Off")

    result = sync_candidates_to_anki([_candidate()], "English", client=client)

    assert result.added == 0
    assert result.updated == 1
    actions = [action for action, _ in client.calls]
    assert actions == ["createDeck", "modelNames", "findNotes", "notesInfo", "updateNoteFields"]
    update_params = client.calls[-1][1]
    assert update_params["note"]["id"] == 123
    assert update_params["note"]["fields"]["Expression"] == "pay off"


def _candidate() -> Candidate:
    return Candidate(
        expression="pay off",
        meaning_ko="성과를 내다",
        meaning_en="to produce a good result",
        example_from_subtitle="The work paid off.",
    )
