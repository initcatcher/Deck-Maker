from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .anki import build_deck
from .anki_connect import AnkiConnectClient, sync_candidates_to_anki
from .candidates import Candidate, remove_duplicates, write_candidates
from .paths import default_run_dir, runs_root
from .subtitles import download_subtitles
from .transcript import parse_subtitle_file, write_transcript

TRANSCRIPT_CHAR_LIMIT = 60_000

EXTRACTION_RULES = """Selection rules for choosing candidates:
- Prefer expressions that are actually useful in everyday conversation.
- Use the exact subtitle sentence as the example whenever possible.
- Return 5 to 20 candidates unless the transcript is too short.
- Avoid proper nouns, filler words, and obvious words unless the usage is idiomatic.
- If the subtitles look noisy or unreliable, return fewer high-confidence candidates.

Each candidate must include these fields: expression, meaning_ko, meaning_en, \
example_from_subtitle."""


def prepare_video(url: str, sub_langs: str = "en", allow_auto_subs: bool = True) -> dict[str, Any]:
    """Download subtitles for a YouTube video and prepare a transcript for extraction.

    This is step 1 of the workflow: prepare -> extract -> show user for review -> sync.
    Call this first with the video URL. It downloads subtitles, normalizes them into a
    transcript, and writes run metadata to disk. The response includes the full
    transcript text and the selection rules to use when extracting vocabulary
    candidates from it. After extracting candidates, present them to the user for
    review before calling sync_to_anki.

    Args:
        url: YouTube video URL.
        sub_langs: Comma-separated subtitle language codes to try, in order of
            preference (default: "en").
        allow_auto_subs: Whether to fall back to auto-generated captions if manual
            subtitles are not available (default: True).

    Returns:
        A dict with video_id, title, subtitle_language, subtitle_automatic, run_dir,
        transcript (full text, truncated with a pointer to transcript.txt if very
        long), and extraction_rules (guidance for selecting good candidates).
    """
    run_dir = default_run_dir(runs_root(), url)
    result = download_subtitles(
        url,
        run_dir,
        _split_langs(sub_langs),
        allow_auto_subs=allow_auto_subs,
    )
    chunks = parse_subtitle_file(result.subtitle_path)
    if not chunks:
        raise RuntimeError(f"No transcript text could be parsed from {result.subtitle_path}")

    transcript_path = run_dir / "transcript.txt"
    metadata_path = run_dir / "metadata.json"
    write_transcript(chunks, transcript_path)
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

    transcript_text = transcript_path.read_text(encoding="utf-8")
    if len(transcript_text) > TRANSCRIPT_CHAR_LIMIT:
        transcript_text = (
            transcript_text[:TRANSCRIPT_CHAR_LIMIT]
            + f"\n\n[transcript truncated; full text at {transcript_path}]"
        )

    return {
        "video_id": result.video_id,
        "title": result.title,
        "subtitle_language": result.language,
        "subtitle_automatic": result.automatic,
        "run_dir": str(run_dir),
        "transcript": transcript_text,
        "extraction_rules": EXTRACTION_RULES,
    }


def submit_candidates(video_id: str, candidates: list[dict[str, Any]]) -> dict[str, Any]:
    """Persist extracted vocabulary candidates to disk for the artifact trail.

    This is optional before sync_to_anki: it saves candidates.json in the run
    directory so there is a record of what was extracted, independent of the final
    (possibly user-edited) list used to sync. Each candidate is validated; invalid
    items are reported in errors but do not block saving the valid ones.

    Args:
        video_id: The video_id returned by prepare_video (used to locate the run
            directory and backfill source_url/source_title from metadata.json).
        candidates: List of candidate dicts, each with expression, meaning_ko,
            meaning_en, example_from_subtitle (required), plus optional context_note,
            timestamp_start, timestamp_end, difficulty, tags, confidence.

    Returns:
        A dict with saved_path, accepted (count saved), duplicates_removed (count),
        and errors (list of {index, message} for rejected items).
    """
    run_dir = runs_root() / video_id
    metadata = _read_metadata(run_dir)
    parsed, errors = _parse_candidates_lenient(candidates, metadata)
    deduped = remove_duplicates(parsed)
    duplicates_removed = len(parsed) - len(deduped)

    if not deduped:
        detail = "; ".join(f"candidate {err['index']}: {err['message']}" for err in errors)
        raise ValueError(f"No valid candidates to save. {detail}".strip())

    run_dir.mkdir(parents=True, exist_ok=True)
    saved_path = run_dir / "candidates.json"
    write_candidates(saved_path, deduped)

    return {
        "saved_path": str(saved_path),
        "accepted": len(deduped),
        "duplicates_removed": duplicates_removed,
        "errors": errors,
    }


def sync_to_anki(deck_name: str, candidates: list[dict[str, Any]], video_id: str = "") -> dict[str, Any]:
    """Sync approved vocabulary candidates directly into a running Anki deck.

    Before calling this, always show the candidate list to the user and get their
    approval/edits -- never sync unreviewed candidates. This requires Anki to be
    open with the AnkiConnect add-on installed; if that fails, use build_apkg
    instead as a fallback.

    Args:
        deck_name: Name of the Anki deck to add/update notes in (created if needed).
        candidates: Final, user-approved list of candidate dicts.
        video_id: Optional video_id from prepare_video. If given, source_url/title
            are backfilled from metadata.json and an approved.json snapshot is
            written to the run directory.

    Returns:
        A dict with deck_name, added, updated, and total note counts.
    """
    run_dir = runs_root() / video_id if video_id else None
    metadata = _read_metadata(run_dir) if run_dir else {}
    parsed = _parse_candidates_strict(candidates, metadata)
    approved = remove_duplicates(parsed)
    if not approved:
        raise ValueError("No candidates to sync")

    if run_dir is not None:
        run_dir.mkdir(parents=True, exist_ok=True)
        write_candidates(run_dir / "approved.json", approved)

    result = sync_candidates_to_anki(approved, deck_name, client=AnkiConnectClient())
    return {
        "deck_name": result.deck_name,
        "added": result.added,
        "updated": result.updated,
        "total": result.total,
    }


def build_apkg(
    deck_name: str,
    candidates: list[dict[str, Any]],
    video_id: str = "",
    output_path: str = "",
) -> dict[str, Any]:
    """Build a standalone .apkg file instead of syncing live to Anki.

    Use this as a fallback when Anki / AnkiConnect is not running. Tell the user to
    double-click the resulting .apkg file to import it into Anki.

    Args:
        deck_name: Name of the Anki deck to build.
        candidates: Final, user-approved list of candidate dicts.
        video_id: Optional video_id from prepare_video, used to backfill metadata
            and to pick a default output location (the run directory).
        output_path: Optional explicit output file path. Defaults to the run
            directory (if video_id given) or a top-level "output" directory.

    Returns:
        A dict with output_path and count (number of notes written).
    """
    run_dir = runs_root() / video_id if video_id else None
    metadata = _read_metadata(run_dir) if run_dir else {}
    parsed = _parse_candidates_strict(candidates, metadata)
    approved = remove_duplicates(parsed)
    if not approved:
        raise ValueError("No candidates to build")

    if output_path:
        target = Path(output_path)
    elif run_dir is not None:
        target = run_dir / f"{_safe_filename(deck_name)}.apkg"
    else:
        output_dir = runs_root().parent / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / f"{_safe_filename(deck_name)}.apkg"

    build_deck(approved, deck_name, target)
    return {"output_path": str(target), "count": len(approved)}


def list_anki_decks() -> list[str]:
    """List the names of decks in the currently running Anki instance.

    Use this to confirm or choose the target deck name before calling sync_to_anki.
    Requires Anki to be open with the AnkiConnect add-on installed.
    """
    client = AnkiConnectClient()
    result = client.request("deckNames")
    return list(result or [])


def _read_metadata(run_dir: Path | None) -> dict[str, Any]:
    if run_dir is None:
        return {}
    path = run_dir / "metadata.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _split_langs(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in value).strip("-") or "deck"


def _parse_candidates_lenient(
    candidates: list[dict[str, Any]],
    metadata: dict[str, Any],
) -> tuple[list[Candidate], list[dict[str, Any]]]:
    source_url = str(metadata.get("source_url", ""))
    source_title = str(metadata.get("source_title", ""))
    parsed: list[Candidate] = []
    errors: list[dict[str, Any]] = []
    for index, item in enumerate(candidates, start=1):
        if not isinstance(item, dict):
            errors.append({"index": index, "message": "expected object"})
            continue
        try:
            parsed.append(Candidate.from_dict(item, source_url=source_url, source_title=source_title))
        except ValueError as exc:
            errors.append({"index": index, "message": str(exc)})
    return parsed, errors


def _parse_candidates_strict(candidates: list[dict[str, Any]], metadata: dict[str, Any]) -> list[Candidate]:
    parsed, errors = _parse_candidates_lenient(candidates, metadata)
    if errors:
        detail = "; ".join(f"candidate {err['index']}: {err['message']}" for err in errors)
        raise ValueError(f"Invalid candidates: {detail}")
    return parsed


mcp = FastMCP("deck-maker")
mcp.tool()(prepare_video)
mcp.tool()(submit_candidates)
mcp.tool()(sync_to_anki)
mcp.tool()(build_apkg)
mcp.tool()(list_anki_decks)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
