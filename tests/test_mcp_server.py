from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from deck_maker import mcp_server
from deck_maker.anki import MODEL_NAME
from deck_maker.subtitles import SubtitleDownload

VTT_FIXTURE = """WEBVTT

00:00:01.000 --> 00:00:03.000
I look up to her.

00:00:03.000 --> 00:00:05.000
That paid off.
"""


class FakeAnkiClient:
    def __init__(self, model_exists: bool = True, existing_expression: str | None = None) -> None:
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
                    "fields": {"Expression": {"value": self.existing_expression}},
                }
            ]
        if action == "addNote":
            return 456
        return None


def _candidate_dict(expression: str = "pay off") -> dict[str, str]:
    return {
        "expression": expression,
        "meaning_ko": "성과를 내다",
        "meaning_en": "to produce a good result",
        "example_from_subtitle": "The work paid off.",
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


def test_submit_candidates_saves_valid_and_reports_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    video_id = "abc123"

    candidates = [
        _candidate_dict("pay off"),
        _candidate_dict("Pay Off"),  # duplicate: same normalized expression + example
        {"expression": "bad"},  # missing required fields
    ]

    result = mcp_server.submit_candidates(video_id, candidates)

    assert result["accepted"] == 1
    assert result["duplicates_removed"] == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["index"] == 3

    saved_path = Path(result["saved_path"])
    assert saved_path == mcp_server.runs_root() / video_id / "candidates.json"
    saved = json.loads(saved_path.read_text(encoding="utf-8"))
    assert len(saved["candidates"]) == 1
    assert saved["candidates"][0]["expression"] == "pay off"


def test_submit_candidates_raises_when_all_invalid(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    with pytest.raises(ValueError):
        mcp_server.submit_candidates("vid", [{"expression": "x"}])


def test_sync_to_anki_adds_and_writes_approved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))
    fake = FakeAnkiClient(model_exists=False)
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
    fake = FakeAnkiClient(model_exists=True, existing_expression="Pay Off")
    monkeypatch.setattr(mcp_server, "AnkiConnectClient", lambda *args, **kwargs: fake)

    result = mcp_server.sync_to_anki("English", [_candidate_dict()])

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

    metadata = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["video_id"] == "video123"
    assert metadata["source_url"] == "https://youtu.be/video123"
    assert metadata["source_title"] == "Test Video"
    assert metadata["subtitle_language"] == "en"
    assert metadata["subtitle_automatic"] is True
    assert metadata["subtitle_path"] == str(transcript_path.parent / "video123.en.vtt")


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


def test_build_apkg_defaults_output_to_run_dir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DECK_MAKER_HOME", str(tmp_path))

    result = mcp_server.build_apkg("English", [_candidate_dict()], video_id="vid1")

    output_path = Path(result["output_path"])
    assert output_path == mcp_server.runs_root() / "vid1" / "English.apkg"
    assert output_path.exists()
    assert result["count"] == 1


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
