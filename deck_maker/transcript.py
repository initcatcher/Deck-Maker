from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path

from .text import normalize_key

TIMESTAMP_RE = re.compile(
    r"(?P<start>\d{1,2}:)?\d{2}:\d{2}[\.,]\d{3}\s+-->\s+(?P<end>\d{1,2}:)?\d{2}:\d{2}[\.,]\d{3}"
)
TAG_RE = re.compile(r"<[^>]+>")


@dataclass(frozen=True)
class TranscriptChunk:
    start: str
    end: str
    text: str


def normalize_subtitle_text(raw: str) -> str:
    text = TAG_RE.sub("", raw)
    text = html.unescape(text)
    text = re.sub(r"\{\\.*?\}", "", text)
    text = re.sub(r"\[(music|applause|laughter)\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def parse_subtitle_file(path: Path) -> list[TranscriptChunk]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    chunks: list[TranscriptChunk] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        match = TIMESTAMP_RE.search(line)
        if not match:
            idx += 1
            continue

        start, end = _split_timestamp_line(line)
        idx += 1
        text_lines: list[str] = []
        while idx < len(lines) and lines[idx].strip():
            text_lines.append(lines[idx].strip())
            idx += 1
        text = normalize_subtitle_text(" ".join(text_lines))
        if text:
            chunks.append(TranscriptChunk(start=start, end=end, text=text))
        idx += 1
    return _dedupe_adjacent(chunks)


def write_transcript(chunks: list[TranscriptChunk], path: Path) -> None:
    lines = [f"[{chunk.start} --> {chunk.end}] {chunk.text}" for chunk in chunks]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _split_timestamp_line(line: str) -> tuple[str, str]:
    left, right = line.split("-->", 1)
    start = left.strip()
    end = right.strip().split(" ", 1)[0]
    return start.replace(",", "."), end.replace(",", ".")


def _dedupe_adjacent(chunks: list[TranscriptChunk]) -> list[TranscriptChunk]:
    deduped: list[TranscriptChunk] = []
    for chunk in chunks:
        if _is_noise(chunk.text):
            continue
        if not deduped:
            deduped.append(chunk)
            continue

        previous = deduped[-1]
        previous_norm = normalize_key(previous.text)
        current_norm = normalize_key(chunk.text)
        if previous_norm == current_norm or current_norm in previous_norm:
            continue
        if previous_norm in current_norm:
            deduped[-1] = TranscriptChunk(start=previous.start, end=chunk.end, text=chunk.text)
            continue

        merged = _merge_overlap(previous.text, chunk.text)
        if merged and len(merged.split()) <= 36:
            deduped[-1] = TranscriptChunk(start=previous.start, end=chunk.end, text=merged)
            continue
        deduped.append(chunk)
    return deduped


def _merge_overlap(left: str, right: str) -> str | None:
    left_words = left.split()
    right_words = right.split()
    max_overlap = min(len(left_words), len(right_words))
    for size in range(max_overlap, 2, -1):
        if [word.casefold() for word in left_words[-size:]] == [word.casefold() for word in right_words[:size]]:
            return " ".join([*left_words, *right_words[size:]])
    return None


def _is_noise(text: str) -> bool:
    return normalize_key(text) in {"[music]", "[applause]", "[laughter]"}
