from pathlib import Path

from deck_maker.transcript import parse_subtitle_file


def test_parse_vtt_with_tags(tmp_path: Path) -> None:
    path = tmp_path / "sample.vtt"
    path.write_text(
        """WEBVTT

00:00:01.000 --> 00:00:03.000
I <b>look up to</b> her.

00:00:03.000 --> 00:00:04.000
I look up to her.

00:00:05.000 --> 00:00:07.000
That paid off.
""",
        encoding="utf-8",
    )

    chunks = parse_subtitle_file(path)

    assert [chunk.text for chunk in chunks] == ["I look up to her.", "That paid off."]
    assert chunks[0].start == "00:00:01.000"
