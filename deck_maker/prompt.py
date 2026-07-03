from __future__ import annotations

from pathlib import Path


PROMPT_TEMPLATE = """# Task
Read `transcript.txt` and extract useful English vocabulary, idioms, phrasal verbs, and reusable expressions for a Korean learner.

# Output
Write only valid JSON to `candidates.json` using this shape:

```json
{
  "candidates": [
    {
      "expression": "look up to",
      "meaning_ko": "존경하다",
      "meaning_en": "to admire or respect someone",
      "example_from_subtitle": "I really look up to my older sister."
    }
  ]
}
```

# Selection Rules
- Prefer expressions that are actually useful in conversation.
- Use the exact subtitle sentence when possible.
- Return 5 to 20 candidates unless the transcript is too short.
- Avoid proper nouns, filler words, and obvious words unless the usage is idiomatic.
- If subtitles look noisy or unreliable, return fewer high-confidence candidates.
"""


def write_prompt(path: Path, source_url: str, source_title: str) -> None:
    path.write_text(PROMPT_TEMPLATE, encoding="utf-8")
