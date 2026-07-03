from pathlib import Path

from deck_maker.prompt import write_prompt


def test_write_prompt_keeps_json_template(tmp_path: Path) -> None:
    path = tmp_path / "extract_prompt.md"

    write_prompt(path, "https://youtu.be/example", "Example Title")

    text = path.read_text(encoding="utf-8")
    assert '"candidates": [' in text
    assert '"expression": "look up to"' in text
    assert '"example_from_subtitle": "I really look up to my older sister."' in text
    assert "source_url" not in text
    assert "context_note" not in text
