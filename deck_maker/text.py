from __future__ import annotations


def normalize_key(value: str) -> str:
    return " ".join(value.casefold().split())


def split_langs(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in value).strip("-") or "deck"
