from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .text import normalize_key

# Old field names (v0.1.0) -> new field names (v0.2.0). Applied only when the
# new key is absent, so old candidates.json files keep loading.
ALIASES = {
    "meaning_ko": "meaning",
    "meaning_en": "meaning_target",
    "example_from_subtitle": "example",
}


@dataclass
class Candidate:
    expression: str
    meaning: str
    example: str
    meaning_target: str = ""
    source_url: str = ""
    source_title: str = ""

    @classmethod
    def from_dict(cls, raw: dict[str, Any], source_url: str = "", source_title: str = "") -> "Candidate":
        raw = dict(raw)
        for old_key, new_key in ALIASES.items():
            if new_key not in raw and old_key in raw:
                raw[new_key] = raw[old_key]

        required = ["expression", "meaning", "example"]
        missing = [key for key in required if not str(raw.get(key, "")).strip()]
        if missing:
            raise ValueError(f"missing required fields: {', '.join(missing)}")

        return cls(
            expression=str(raw["expression"]).strip(),
            meaning=str(raw["meaning"]).strip(),
            example=str(raw["example"]).strip(),
            meaning_target=str(raw.get("meaning_target", "")).strip(),
            source_url=str(raw.get("source_url") or source_url).strip(),
            source_title=str(raw.get("source_title") or source_title).strip(),
        )


def candidate_to_vocab_fields(candidate: Candidate) -> dict[str, str]:
    """Map a Candidate to the Anki field names of the `vocab` note type."""
    return {
        "Expression": candidate.expression,
        "Meaning": candidate.meaning,
        "MeaningTarget": candidate.meaning_target,
        "Example": candidate.example,
        "Source": source_field(candidate.source_title, candidate.source_url),
    }


def source_field(source_title: str, source_url: str) -> str:
    if source_title and source_url:
        return f"{source_title} — {source_url}"
    return source_title or source_url


def load_candidates(path: Path, source_url: str = "", source_title: str = "") -> list[Candidate]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON: {exc}") from exc

    if isinstance(raw, dict) and "candidates" in raw:
        raw_candidates = raw["candidates"]
    else:
        raw_candidates = raw
    if not isinstance(raw_candidates, list):
        raise ValueError("candidate JSON must be a list or an object with a candidates list")

    candidates: list[Candidate] = []
    errors: list[str] = []
    for index, item in enumerate(raw_candidates, start=1):
        if not isinstance(item, dict):
            errors.append(f"candidate {index}: expected object")
            continue
        try:
            candidates.append(Candidate.from_dict(item, source_url=source_url, source_title=source_title))
        except ValueError as exc:
            errors.append(f"candidate {index}: {exc}")
    if errors:
        raise ValueError("\n".join(errors))
    return candidates


def write_candidates(path: Path, candidates: list[Candidate]) -> None:
    payload = {"candidates": [asdict(candidate) for candidate in candidates]}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def remove_duplicates(candidates: list[Candidate]) -> list[Candidate]:
    seen: set[tuple[str, str]] = set()
    unique: list[Candidate] = []
    for candidate in candidates:
        key = (normalize_key(candidate.expression), normalize_key(candidate.example))
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique
