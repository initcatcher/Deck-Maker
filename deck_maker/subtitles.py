from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SubtitleDownload:
    subtitle_path: Path
    video_id: str
    title: str
    language: str
    automatic: bool


def write_run_metadata(run_dir: Path, url: str, result: SubtitleDownload) -> Path:
    """Write the run's metadata.json (shared by the CLI and the MCP server)."""
    metadata_path = run_dir / "metadata.json"
    metadata_path.write_text(
        json.dumps(
            {
                "source_url": url,
                "source_title": result.title,
                "video_id": result.video_id,
                "subtitle_language": result.language,
                "subtitle_automatic": result.automatic,
                "subtitle_path": str(result.subtitle_path),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return metadata_path


def download_subtitles(
    url: str,
    run_dir: Path,
    sub_langs: list[str],
    allow_auto_subs: bool = False,
) -> SubtitleDownload:
    try:
        from yt_dlp import YoutubeDL
    except ImportError as exc:
        raise RuntimeError("yt-dlp is required. Run `uv sync` or install yt-dlp.") from exc

    run_dir.mkdir(parents=True, exist_ok=True)
    metadata_opts: dict[str, Any] = {"quiet": True, "no_warnings": True, "skip_download": True}
    with YoutubeDL(metadata_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    video_id = str(info.get("id") or "video")
    title = str(info.get("title") or video_id)
    language, automatic = _select_subtitle(info, sub_langs, allow_auto_subs)

    output = run_dir / "%(id)s.%(ext)s"
    download_opts: dict[str, Any] = {
        "quiet": True,
        "skip_download": True,
        "outtmpl": str(output),
        "subtitleslangs": [language],
        "subtitlesformat": "vtt/srt/best",
        "writesubtitles": not automatic,
        "writeautomaticsub": automatic,
    }
    with YoutubeDL(download_opts) as ydl:
        ydl.download([url])

    subtitle_path = _find_subtitle(run_dir, video_id, language)
    if subtitle_path is None:
        raise RuntimeError(f"yt-dlp did not create a subtitle file for language `{language}`")
    return SubtitleDownload(subtitle_path, video_id, title, language, automatic)


def _select_subtitle(info: dict[str, Any], sub_langs: list[str], allow_auto_subs: bool) -> tuple[str, bool]:
    subtitles = info.get("subtitles") or {}
    auto_subtitles = info.get("automatic_captions") or {}
    for lang in sub_langs:
        if lang in subtitles:
            return lang, False
    if allow_auto_subs:
        for lang in sub_langs:
            if lang in auto_subtitles:
                return lang, True
    available = sorted(set(subtitles) | set(auto_subtitles))
    hint = ", ".join(available[:20]) or "none"
    raise RuntimeError(
        "No usable subtitles found. Try `yt-dlp --list-subs <url>` or pass "
        f"`--allow-auto-subs`. Available subtitle languages: {hint}"
    )


def _find_subtitle(run_dir: Path, video_id: str, language: str) -> Path | None:
    candidates = sorted(run_dir.glob(f"{video_id}.{language}.*")) + sorted(run_dir.glob(f"{video_id}.*.{language}.*"))
    for path in candidates:
        if path.suffix.lower() in {".vtt", ".srt"}:
            return path
    for path in sorted(run_dir.glob("*.vtt")) + sorted(run_dir.glob("*.srt")):
        return path
    return None
