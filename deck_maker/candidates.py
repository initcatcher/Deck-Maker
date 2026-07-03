from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .text import normalize_key

DIFFICULTIES = {"easy", "medium", "hard"}


@dataclass
class Candidate:
    expression: str
    meaning_ko: str
    meaning_en: str
    example_from_subtitle: str
    context_note: str = ""
    timestamp_start: str = ""
    timestamp_end: str = ""
    source_url: str = ""
    source_title: str = ""
    difficulty: str = "medium"
    tags: list[str] = field(default_factory=list)
    confidence: float = 0.0

    @classmethod
    def from_dict(cls, raw: dict[str, Any], source_url: str = "", source_title: str = "") -> "Candidate":
        required = ["expression", "meaning_ko", "meaning_en", "example_from_subtitle"]
        missing = [key for key in required if not str(raw.get(key, "")).strip()]
        if missing:
            raise ValueError(f"missing required fields: {', '.join(missing)}")

        difficulty = str(raw.get("difficulty", "medium")).lower()
        if difficulty not in DIFFICULTIES:
            difficulty = "medium"

        tags = raw.get("tags", [])
        if isinstance(tags, str):
            tags = [tag.strip() for tag in tags.split(",") if tag.strip()]
        if not isinstance(tags, list):
            tags = []

        try:
            confidence = float(raw.get("confidence", 0.0))
        except (TypeError, ValueError):
            confidence = 0.0

        return cls(
            expression=str(raw["expression"]).strip(),
            meaning_ko=str(raw["meaning_ko"]).strip(),
            meaning_en=str(raw["meaning_en"]).strip(),
            example_from_subtitle=str(raw["example_from_subtitle"]).strip(),
            context_note=str(raw.get("context_note", "")).strip(),
            timestamp_start=str(raw.get("timestamp_start", "")).strip(),
            timestamp_end=str(raw.get("timestamp_end", "")).strip(),
            source_url=str(raw.get("source_url") or source_url).strip(),
            source_title=str(raw.get("source_title") or source_title).strip(),
            difficulty=difficulty,
            tags=[str(tag).strip() for tag in tags if str(tag).strip()],
            confidence=max(0.0, min(1.0, confidence)),
        )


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
        key = (normalize_key(candidate.expression), normalize_key(candidate.example_from_subtitle))
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique
