from __future__ import annotations


def normalize_key(value: str) -> str:
    return " ".join(value.casefold().split())
