from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .candidates import Candidate, candidate_to_vocab_fields
from .note_types import NOTE_TYPES, NoteType
from .text import normalize_key

ANKI_CONNECT_URL = "http://127.0.0.1:8765"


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


def sync_notes(
    notes: list[dict[str, str]],
    deck_name: str,
    note_type: NoteType,
    client: Any = None,
) -> SyncResult:
    if not notes:
        raise ValueError("No notes to sync")
    client = client or AnkiConnectClient()
    _ensure_deck_and_model(client, deck_name, note_type)
    existing = _existing_notes_by_key(client, deck_name, note_type)

    added = 0
    updated = 0
    for fields in notes:
        key = normalize_key(fields.get(note_type.dedup_field, ""))
        note_id = existing.get(key)
        if note_id is None:
            client.request(
                "addNote",
                {
                    "note": {
                        "deckName": deck_name,
                        "modelName": note_type.model_name,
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

    return SyncResult(deck_name=deck_name, added=added, updated=updated, total=len(notes))


def sync_candidates_to_anki(
    candidates: list[Candidate],
    deck_name: str,
    client: Any = None,
) -> SyncResult:
    """Compat wrapper: map Candidates to `vocab` (v2 model) fields and sync them."""
    if not candidates:
        raise ValueError("No approved candidates to sync")
    notes = [candidate_to_vocab_fields(candidate) for candidate in candidates]
    return sync_notes(notes, deck_name, NOTE_TYPES["vocab"], client=client)


def _ensure_deck_and_model(client: Any, deck_name: str, note_type: NoteType) -> None:
    client.request("createDeck", {"deck": deck_name})
    model_names = client.request("modelNames") or []
    if note_type.model_name in model_names:
        return
    params: dict[str, Any] = {
        "modelName": note_type.model_name,
        "inOrderFields": note_type.fields,
        "css": note_type.css,
        "cardTemplates": [
            {
                "Name": template["name"],
                "Front": template["qfmt"],
                "Back": template["afmt"],
            }
            for template in note_type.card_templates
        ],
    }
    if note_type.is_cloze:
        params["isCloze"] = True
    client.request("createModel", params)


def _existing_notes_by_key(client: Any, deck_name: str, note_type: NoteType) -> dict[str, int]:
    query = f'deck:"{deck_name}" note:"{note_type.model_name}"'
    note_ids = client.request("findNotes", {"query": query}) or []
    if not note_ids:
        return {}
    notes = client.request("notesInfo", {"notes": note_ids}) or []
    existing: dict[str, int] = {}
    for note in notes:
        value = note.get("fields", {}).get(note_type.dedup_field, {}).get("value", "")
        if value:
            existing[normalize_key(value)] = int(note["noteId"])
    return existing
