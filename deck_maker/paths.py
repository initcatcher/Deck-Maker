from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def safe_slug(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in value.strip())
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:80] or "video"


def video_id_from_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.hostname in {"youtu.be", "www.youtu.be"}:
        return safe_slug(parsed.path.strip("/"))
    query_id = parse_qs(parsed.query).get("v", [""])[0]
    return safe_slug(query_id or parsed.path.strip("/") or "video")


def default_run_dir(base_dir: Path, url: str) -> Path:
    return base_dir / video_id_from_url(url)


def home_dir() -> Path:
    home = os.environ.get("DECK_MAKER_HOME")
    return Path(home).expanduser() if home else Path.home() / ".deck-maker"


def runs_root() -> Path:
    return home_dir() / "runs"
