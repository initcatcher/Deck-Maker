from __future__ import annotations

import json
import re
import sqlite3
import zipfile
from pathlib import Path
from typing import Any

import pytest

from deck_maker import mcp_server
from deck_maker.note_types import NOTE_TYPES
from deck_maker.subtitles import SubtitleDownload

VTT_FIXTURE = """WEBVTT

00:00:01.000 --> 00:00:03.000
I look up to her.

00:00:03.000 --> 00:00:05.000
That paid off.
"""


class FakeAnkiClient:
    """A minimal in-memory stand-in for AnkiConnect that keeps state across calls,
    so sequential add_cards/sync_to_anki calls behave like a real Anki instance
    (create-once models, add-then-update dedup)."""

    def __init__(self) -> None:
        self.created_models: dict[str, dict[str, Any]] = {}
        self.notes: dict[int, dict[str, Any]] = {}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self._next_id = 1000

    def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
        params = params or {}
        self.calls.append((action, params))
        if action == "createDeck":
            return None
        if action == "modelNames":
            return list(self.created_models)
        if action == "createModel":
            self.created_models[params["modelName"]] = params
            return None
        if action == "findNotes":
            match = re.search(r'deck:"([^"]*)" note:"([^"]*)"', params["query"])
            deck, model = match.group(1), match.group(2)
            return [
                note_id
                for note_id, note in self.notes.items()
                if note["deck"] == deck and note["model"] == model
            ]
        if action == "notesInfo":
            result = []
            for note_id in params["notes"]:
                note = self.notes[note_id]
                result.append(
                    {
                        "noteId": note_id,
                        "fields": {key: {"value": value} for key, value in note["fields"].items()},
                    }
                )
            return result
        if action == "addNote":
            note = params["note"]
            note_id = self._next_id
            self._next_id += 1
            self.notes[note_id] = {
                "deck": note["deckName"],
                "model": note["modelName"],
                "fields": dict(note["fields"]),
            }
            return note_id
        if action == "updateNoteFields":
            note = params["note"]
            self.notes[note["id"]]["fields"] = dict(note["fields"])
            return None
        return None


def _candidate_dict(expression: str = "pay off") -> dict[str, str]:
    return {
        "expression": expression,
        "meaning": "성과를 내다",
        "meaning_target": "to produce a good result",
        "example": "The work paid off.",
    }


def _large_vtt(count: int = 2000) -> str:
    lines = ["WEBVTT", ""]
    for i in range(count):
        lines.append("00:00:01.000 --> 00:00:02.000")
        lines.append(f"This is unique filler sentence number {i} for padding test data.")
        lines.append("")
    return "\n".join(lines)


def test_runs_root_respects_deck_maker_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    assert mcp_server.runs_root() == tmp_path / "runs"


def test_extraction_rules_includes_target_and_native_language() -> None:
    rules = mcp_server.extraction_rules("Chinese", "Korean")

    assert "Chinese" in rules
    assert "Korean" in rules


def test_prepare_video_writes_transcript_and_metadata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    def fake_download_subtitles(
        url: str, run_dir: Path, sub_langs: list[str], allow_auto_subs: bool = False
    ) -> SubtitleDownload:
        run_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = run_dir / "video123.en.vtt"
        subtitle_path.write_text(VTT_FIXTURE, encoding="utf-8")
        return SubtitleDownload(
            subtitle_path=subtitle_path,
            video_id="video123",
            title="Test Video",
            language="en",
            automatic=True,
        )

    monkeypatch.setattr(mcp_server, "download_subtitles", fake_download_subtitles)

    result = mcp_server.prepare_video("https://youtu.be/video123")

    assert result["video_id"] == "video123"
    assert result["title"] == "Test Video"
    assert result["subtitle_language"] == "en"
    assert result["subtitle_automatic"] is True

    run_dir = Path(result["run_dir"])
    assert run_dir == mcp_server.runs_root() / "video123"

    transcript_path = run_dir / "transcript.txt"
    assert transcript_path.exists()
    full_text = transcript_path.read_text(encoding="utf-8")
    # small transcript: no truncation should be applied
    assert result["transcript"] == full_text
    assert "look up to her" in result["transcript"]
    assert "expression" in result["extraction_rules"]
    # defaults: target_lang=English, native_lang=Korean
    assert "English" in result["extraction_rules"]
    assert "Korean" in result["extraction_rules"]

    metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["video_id"] == "video123"
    assert metadata["source_url"] == "https://youtu.be/video123"
    assert metadata["source_title"] == "Test Video"
    assert metadata["subtitle_language"] == "en"
    assert metadata["subtitle_automatic"] is True
    assert metadata["subtitle_path"] == str(transcript_path.parent / "video123.en.vtt")


def test_prepare_video_uses_explicit_language_args(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    def fake_download_subtitles(
        url: str, run_dir: Path, sub_langs: list[str], allow_auto_subs: bool = False
    ) -> SubtitleDownload:
        run_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = run_dir / "video123.en.vtt"
        subtitle_path.write_text(VTT_FIXTURE, encoding="utf-8")
        return SubtitleDownload(subtitle_path, "video123", "Test Video", "en", True)

    monkeypatch.setattr(mcp_server, "download_subtitles", fake_download_subtitles)

    result = mcp_server.prepare_video(
        "https://youtu.be/video123", target_lang="Chinese", native_lang="Korean"
    )

    assert "Chinese" in result["extraction_rules"]
    assert "Korean" in result["extraction_rules"]


def test_prepare_video_raises_when_no_transcript_chunks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    def fake_download_subtitles(
        url: str, run_dir: Path, sub_langs: list[str], allow_auto_subs: bool = False
    ) -> SubtitleDownload:
        run_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = run_dir / "empty.en.vtt"
        subtitle_path.write_text("WEBVTT\n", encoding="utf-8")
        return SubtitleDownload(subtitle_path, "empty", "Empty", "en", False)

    monkeypatch.setattr(mcp_server, "download_subtitles", fake_download_subtitles)

    with pytest.raises(RuntimeError):
        mcp_server.prepare_video("https://youtu.be/empty")


def test_prepare_video_truncates_long_transcript(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    def fake_download_subtitles(
        url: str, run_dir: Path, sub_langs: list[str], allow_auto_subs: bool = False
    ) -> SubtitleDownload:
        run_dir.mkdir(parents=True, exist_ok=True)
        subtitle_path = run_dir / "biggo.en.vtt"
        subtitle_path.write_text(_large_vtt(), encoding="utf-8")
        return SubtitleDownload(subtitle_path, "biggo", "Big Video", "en", False)

    monkeypatch.setattr(mcp_server, "download_subtitles", fake_download_subtitles)

    result = mcp_server.prepare_video("https://youtu.be/biggo")

    transcript_path = Path(result["run_dir"]) / "transcript.txt"
    full_text = transcript_path.read_text(encoding="utf-8")
    assert len(full_text) > mcp_server.TRANSCRIPT_CHAR_LIMIT
    assert len(result["transcript"]) < len(full_text)
    assert str(transcript_path) in result["transcript"]


def test_add_cards_vocab_adds_and_dedups_within_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    cards = [_candidate_dict("pay off"), _candidate_dict("Pay Off")]
    result = mcp_server.add_cards(
        "English", "vocab", cards, source_url="https://youtu.be/x", source_title="Title"
    )

    assert result["note_type"] == "vocab"
    assert result["added"] == 1
    assert result["updated"] == 0
    assert result["total"] == 1
    assert result["errors"] == []

    created = fake.created_models[NOTE_TYPES["vocab"].model_name]
    assert "isCloze" not in created
    note = next(iter(fake.notes.values()))
    assert note["fields"]["Source"] == "Title — https://youtu.be/x"


def test_add_cards_basic_creates_model_and_sets_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.add_cards(
        "General",
        "basic",
        [{"front": "capital of France", "back": "Paris"}],
        source_url="https://example.com/geo",
        source_title="Geo Facts",
    )

    assert result["note_type"] == "basic"
    assert result["added"] == 1
    assert result["errors"] == []

    created = fake.created_models[NOTE_TYPES["basic"].model_name]
    assert "isCloze" not in created
    note = next(iter(fake.notes.values()))
    assert note["fields"]["Source"] == "Geo Facts — https://example.com/geo"


def test_add_cards_basic_requires_front_and_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.add_cards(
        "General",
        "basic",
        [{"front": "capital of France", "back": "Paris"}, {"front": "", "back": "missing front"}],
    )

    assert result["added"] == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["index"] == 2


def test_add_cards_cloze_creates_cloze_model_and_sets_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.add_cards(
        "CPP",
        "cloze",
        [{"text": "std::vector last element removal: {{c1::pop_back()}}", "extra": "STL"}],
        source_url="https://cppreference.com",
        source_title="cppreference",
    )

    assert result["note_type"] == "cloze"
    assert result["added"] == 1
    created = fake.created_models[NOTE_TYPES["cloze"].model_name]
    assert created["isCloze"] is True
    note = next(iter(fake.notes.values()))
    assert note["fields"]["Source"] == "cppreference — https://cppreference.com"
    assert note["fields"]["Extra"] == "STL"


def test_add_cards_cloze_missing_marker_reports_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.add_cards(
        "CPP",
        "cloze",
        [
            {"text": "std::vector last element removal: {{c1::pop_back()}}"},
            {"text": "no cloze marker here"},
        ],
    )

    assert result["added"] == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["index"] == 2
    assert "cloze marker" in result["errors"][0]["message"]


def test_add_cards_raises_when_all_cards_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    with pytest.raises(ValueError):
        mcp_server.add_cards("CPP", "cloze", [{"text": "no marker"}])


def test_add_cards_unknown_note_type_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    with pytest.raises(ValueError):
        mcp_server.add_cards("Deck", "not-a-real-type", [{"front": "x", "back": "y"}])


def test_add_cards_dedup_add_then_update(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    card = {"text": "{{c1::pop_back()}} removes the last element."}

    first = mcp_server.add_cards("CPP", "cloze", [card])
    assert first["added"] == 1
    assert first["updated"] == 0

    second = mcp_server.add_cards("CPP", "cloze", [card])
    assert second["added"] == 0
    assert second["updated"] == 1


def test_sync_to_anki_adds_and_writes_approved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.sync_to_anki("English", [_candidate_dict()], video_id="vid1")

    assert result == {"deck_name": "English", "added": 1, "updated": 0, "total": 1}
    approved_path = mcp_server.runs_root() / "vid1" / "approved.json"
    assert approved_path.exists()
    saved = json.loads(approved_path.read_text(encoding="utf-8"))
    assert saved["candidates"][0]["expression"] == "pay off"


def test_sync_to_anki_updates_existing_without_video_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    mcp_server.sync_to_anki("English", [_candidate_dict("Pay Off")])
    result = mcp_server.sync_to_anki("English", [_candidate_dict("pay off")])

    assert result["added"] == 0
    assert result["updated"] == 1
    # no video_id -> no run dir/approved.json should be created
    assert not (mcp_server.runs_root()).exists() or list(mcp_server.runs_root().iterdir()) == []


def test_sync_to_anki_raises_on_invalid_candidate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient()
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    with pytest.raises(ValueError):
        mcp_server.sync_to_anki("English", [{"expression": "bad"}])


def test_build_apkg_defaults_output_to_run_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    result = mcp_server.build_apkg("English", [_candidate_dict()], video_id="vid1")

    output_path = Path(result["output_path"])
    assert output_path == mcp_server.runs_root() / "vid1" / "English.apkg"
    assert output_path.exists()
    assert result["count"] == 1


def test_build_apkg_cloze_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    result = mcp_server.build_apkg(
        "CPP",
        [{"text": "{{c1::pop_back()}} removes the last element."}],
        note_type="cloze",
        video_id="vidc",
    )

    output_path = Path(result["output_path"])
    assert output_path.exists()
    assert result["count"] == 1

    collection = tmp_path / "collection.anki2"
    with zipfile.ZipFile(output_path) as package:
        package.extract("collection.anki2", tmp_path)
    connection = sqlite3.connect(collection)
    try:
        flds = connection.execute("select flds from notes").fetchone()[0]
    finally:
        connection.close()
    assert flds.split("\x1f")[0] == "{{c1::pop_back()}} removes the last element."


def test_build_apkg_raises_on_invalid_cards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    with pytest.raises(ValueError):
        mcp_server.build_apkg("CPP", [{"text": "no marker"}], note_type="cloze")


def test_list_anki_decks_uses_deckconnect_client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    class DeckListClient:
        def request(self, action: str, params: dict[str, Any] | None = None) -> Any:
            assert action == "deckNames"
            return ["English", "Default"]

    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: DeckListClient())

    assert mcp_server.list_anki_decks() == ["English", "Default"]


def test_get_config_empty_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    assert mcp_server.get_config() == {}


def test_set_config_merges_and_ignores_empty(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    first = mcp_server.set_config(default_deck="Chinese Deck", native_lang="Korean")
    assert first == {"default_deck": "Chinese Deck", "native_lang": "Korean"}

    second = mcp_server.set_config(target_lang="Chinese")
    assert second == {
        "default_deck": "Chinese Deck",
        "native_lang": "Korean",
        "target_lang": "Chinese",
    }
    assert mcp_server.get_config() == second
