from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .anki import MODEL_NAME
from .candidates import Candidate
from .text import normalize_key


ANKI_CONNECT_URL = "http://127.0.0.1:8765"
FIELDS = ["Expression", "MeaningKorean", "MeaningEnglish", "ExampleFromSubtitle"]
CSS = """
.card { font-family: -apple-system, BlinkMacSystemFont, sans-serif; font-size: 20px; text-align: left; color: #111; background: #fff; }
h2 { font-size: 28px; margin-bottom: 16px; }
"""
CARD_TEMPLATES = [
    {
        "Name": "Expression",
        "Front": "<h2>{{Expression}}</h2>",
        "Back": "{{FrontSide}}<hr><p><b>KO</b>: {{MeaningKorean}}</p><p><b>EN</b>: {{MeaningEnglish}}</p><p><b>Example</b>: {{ExampleFromSubtitle}}</p>",
    }
]


@dataclass(frozen=True)
class SyncResult:
    deck_name: str
    added: int
    updated: int
    total: int


class AnkiConnectClient:
    def __init__(self, url: str = ANKI_CONNECT_URL) -> None:
        self.url = url

    def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
        payload = json.dumps({"action": action, "version": 6, "params": params or {}}).encode("utf-8")
        request = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                raw = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(
                "Cannot connect to AnkiConnect. Open Anki, install/enable AnkiConnect, "
                f"then retry. URL: {self.url}"
            ) from exc

        if raw.get("error"):
            raise RuntimeError(f"AnkiConnect {action} failed: {raw['error']}")
        return raw.get("result")


def sync_candidates_to_anki(
    candidates: list[Candidate],
    deck_name: str,
    client: Any = None,
) -> SyncResult:
    if not candidates:
        raise ValueError("No approved candidates to sync")
    client = client or AnkiConnectClient()
    _ensure_deck_and_model(client, deck_name)
    existing = _existing_notes_by_expression(client, deck_name)

    added = 0
    updated = 0
    for candidate in candidates:
        expression_key = normalize_key(candidate.expression)
        fields = _fields(candidate)
        note_id = existing.get(expression_key)
        if note_id is None:
            client.request(
                "addNote",
                {
                    "note": {
                        "deckName": deck_name,
                        "modelName": MODEL_NAME,
                        "fields": fields,
                        "tags": ["deck-maker"],
                        "options": {
                            "allowDuplicate": False,
                            "duplicateScope": "deck",
                            "duplicateScopeOptions": {
                                "deckName": deck_name,
                                "checkChildren": False,
                                "checkAllModels": False,
                            },
                        },
                    }
                },
            )
            added += 1
            continue

        client.request(
            "updateNoteFields",
            {
                "note": {
                    "id": note_id,
                    "fields": fields,
                }
            },
        )
        updated += 1

    return SyncResult(deck_name=deck_name, added=added, updated=updated, total=len(candidates))


def _ensure_deck_and_model(client: Any, deck_name: str) -> None:
    client.request("createDeck", {"deck": deck_name})
    model_names = client.request("modelNames") or []
    if MODEL_NAME in model_names:
        return
    client.request(
        "createModel",
        {
            "modelName": MODEL_NAME,
            "inOrderFields": FIELDS,
            "css": CSS,
            "cardTemplates": CARD_TEMPLATES,
        },
    )


def _existing_notes_by_expression(client: Any, deck_name: str) -> dict[str, int]:
    query = f'deck:"{deck_name}" note:"{MODEL_NAME}"'
    note_ids = client.request("findNotes", {"query": query}) or []
    if not note_ids:
        return {}
    notes = client.request("notesInfo", {"notes": note_ids}) or []
    existing: dict[str, int] = {}
    for note in notes:
        expression = note.get("fields", {}).get("Expression", {}).get("value", "")
        if expression:
            existing[normalize_key(expression)] = int(note["noteId"])
    return existing


def _fields(candidate: Candidate) -> dict[str, str]:
    return {
        "Expression": candidate.expression,
        "MeaningKorean": candidate.meaning_ko,
        "MeaningEnglish": candidate.meaning_en,
        "ExampleFromSubtitle": candidate.example_from_subtitle,
    }
