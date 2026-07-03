from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from .anki import build_deck_from_notes
from .anki_connect import AnkiConnectClient, sync_notes
from .candidates import Candidate, candidate_to_vocab_fields, remove_duplicates, source_field, write_candidates
from .config import load_config, save_config
from .note_types import NOTE_TYPES, NoteType
from .paths import default_run_dir, runs_root
from .subtitles import download_subtitles, write_run_metadata
from .text import normalize_key, safe_filename, split_langs
from .transcript import parse_subtitle_file, write_transcript

TRANSCRIPT_CHAR_LIMIT = 60_000

DEFAULTS = {"native_lang": "Korean", "target_lang": "English", "sub_langs": "en"}


def extraction_rules(target_lang: str, native_lang: str) -> str:
    """Selection rules text for extracting candidates, tailored to a language pair."""
    return f"""Selection rules for choosing candidates:
- Extract useful {target_lang} expressions with meanings in {native_lang}.
- Prefer expressions that are actually useful in everyday conversation.
- Use the exact subtitle sentence as the example whenever possible.
- Return 5 to 20 candidates unless the transcript is too short.
- Avoid proper nouns, filler words, and obvious words unless the usage is idiomatic.
- If the subtitles look noisy or unreliable, return fewer high-confidence candidates.

Each candidate must include these fields: expression, meaning ({native_lang}), example. \
meaning_target ({target_lang}-language definition) is optional."""


def prepare_video(
    url: str,
    sub_langs: str = "",
    allow_auto_subs: bool = True,
    target_lang: str = "",
    native_lang: str = "",
) -> dict[str, Any]:
    """Download subtitles for a YouTube video and prepare a transcript for extraction.

    This is step 1 of the workflow: prepare -> extract -> show user for review -> sync.
    Call this first with the video URL. It downloads subtitles, normalizes them into a
    transcript, and writes run metadata to disk. The response includes the full
    transcript text and the selection rules to use when extracting candidates from it,
    tailored to the target/native language pair. After extracting candidates, present
    them to the user for review before calling add_cards.

    Args:
        url: YouTube video URL.
        sub_langs: Comma-separated subtitle language codes to try, in order of
            preference. Falls back to the saved config, then "en".
        allow_auto_subs: Whether to fall back to auto-generated captions if manual
            subtitles are not available (default: True).
        target_lang: The language being learned (e.g. "Chinese"). Falls back to the
            saved config, then "English".
        native_lang: The learner's native language (e.g. "Korean"). Falls back to the
            saved config, then "Korean".

    Returns:
        A dict with video_id, title, subtitle_language, subtitle_automatic, run_dir,
        transcript (full text, truncated with a pointer to transcript.txt if very
        long), and extraction_rules (guidance for selecting good candidates).
    """
    config = load_config()
    resolved_sub_langs = sub_langs or config.get("sub_langs") or DEFAULTS["sub_langs"]
    resolved_target_lang = target_lang or config.get("target_lang") or DEFAULTS["target_lang"]
    resolved_native_lang = native_lang or config.get("native_lang") or DEFAULTS["native_lang"]

    run_dir = default_run_dir(runs_root(), url)
    result = download_subtitles(
        url,
        run_dir,
        split_langs(resolved_sub_langs),
        allow_auto_subs=allow_auto_subs,
    )
    chunks = parse_subtitle_file(result.subtitle_path)
    if not chunks:
        raise RuntimeError(f"No transcript text could be parsed from {result.subtitle_path}")

    transcript_path = run_dir / "transcript.txt"
    write_transcript(chunks, transcript_path)
    write_run_metadata(run_dir, url, result)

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
        "extraction_rules": extraction_rules(resolved_target_lang, resolved_native_lang),
    }


def add_cards(
    deck_name: str,
    note_type: str,
    cards: list[dict[str, Any]],
    source_url: str = "",
    source_title: str = "",
    video_id: str = "",
) -> dict[str, Any]:
    """Add cards to an Anki deck via AnkiConnect, creating the deck/note model if needed.

    This is the main entry point for saving cards. Always show the candidate cards to
    the user and get their approval/edits before calling this -- never sync unreviewed
    cards. This requires Anki to be open with the AnkiConnect add-on installed; if that
    fails, use build_apkg instead as a fallback.

    Args:
        deck_name: Name of the Anki deck to add/update notes in (created if needed).
        note_type: One of "vocab" (expression/meaning/example), "basic"
            (front/back question-answer), or "cloze" (fill-in-the-blank).
        cards: Final, user-approved list of card dicts. Shape depends on note_type:
            vocab: {expression, meaning, example, meaning_target?} (also accepts the
                legacy meaning_ko/meaning_en/example_from_subtitle keys).
            basic: {front, back} -- both required, non-empty.
            cloze: {text, extra?} -- text must contain a cloze marker like
                "{{c1::answer}}".
        source_url: Optional source URL to record in the Source field of each card.
        source_title: Optional source title to record in the Source field.
        video_id: Optional video_id from prepare_video. If given and source_url/title
            are not passed explicitly, they are backfilled from metadata.json.

    Returns:
        A dict with deck_name, note_type, added, updated, total note counts, and
        errors (list of {index, message} for cards that failed validation).
    """
    if note_type not in NOTE_TYPES:
        raise ValueError(f"Unknown note_type {note_type!r}. Expected one of {sorted(NOTE_TYPES)}")
    resolved_note_type = NOTE_TYPES[note_type]

    run_dir = runs_root() / video_id if video_id else None
    metadata = _read_metadata(run_dir) if run_dir else {}
    resolved_source_url = source_url or metadata.get("source_url", "")
    resolved_source_title = source_title or metadata.get("source_title", "")

    notes, errors = _build_notes(note_type, cards, resolved_source_url, resolved_source_title)
    deduped = _dedup_notes(resolved_note_type, notes)

    if not deduped:
        detail = "; ".join(f"card {err['index']}: {err['message']}" for err in errors)
        raise ValueError(f"No valid cards to add. {detail}".strip())

    result = sync_notes(deduped, deck_name, resolved_note_type, client=AnkiConnectClient())

    return {
        "deck_name": result.deck_name,
        "note_type": note_type,
        "added": result.added,
        "updated": result.updated,
        "total": result.total,
        "errors": errors,
    }


def sync_to_anki(deck_name: str, candidates: list[dict[str, Any]], video_id: str = "") -> dict[str, Any]:
    """Sync approved vocabulary candidates directly into a running Anki deck.

    Kept for backward compatibility; prefer add_cards(note_type="vocab", ...) for new
    integrations, which also supports "basic" and "cloze" note types.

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
    if video_id:
        run_dir = runs_root() / video_id
        metadata = _read_metadata(run_dir)
        parsed = _parse_candidates_strict(candidates, metadata)
        approved = remove_duplicates(parsed)
        if not approved:
            raise ValueError("No candidates to sync")
        run_dir.mkdir(parents=True, exist_ok=True)
        write_candidates(run_dir / "approved.json", approved)

    result = add_cards(deck_name, "vocab", candidates, video_id=video_id)
    return {
        "deck_name": result["deck_name"],
        "added": result["added"],
        "updated": result["updated"],
        "total": result["total"],
    }


def build_apkg(
    deck_name: str,
    cards: list[dict[str, Any]],
    note_type: str = "vocab",
    source_url: str = "",
    source_title: str = "",
    video_id: str = "",
    output_path: str = "",
) -> dict[str, Any]:
    """Build a standalone .apkg file instead of syncing live to Anki.

    Use this as a fallback when Anki / AnkiConnect is not running. Tell the user to
    double-click the resulting .apkg file to import it into Anki.

    Args:
        deck_name: Name of the Anki deck to build.
        cards: Final, user-approved list of card dicts (see add_cards for shape).
        note_type: One of "vocab", "basic", or "cloze" (default: "vocab").
        source_url: Optional source URL to record in the Source field of each card.
        source_title: Optional source title to record in the Source field.
        video_id: Optional video_id from prepare_video, used to backfill metadata
            and to pick a default output location (the run directory).
        output_path: Optional explicit output file path. Defaults to the run
            directory (if video_id given) or a top-level "output" directory.

    Returns:
        A dict with output_path and count (number of notes written).
    """
    if note_type not in NOTE_TYPES:
        raise ValueError(f"Unknown note_type {note_type!r}. Expected one of {sorted(NOTE_TYPES)}")
    resolved_note_type = NOTE_TYPES[note_type]

    run_dir = runs_root() / video_id if video_id else None
    metadata = _read_metadata(run_dir) if run_dir else {}
    resolved_source_url = source_url or metadata.get("source_url", "")
    resolved_source_title = source_title or metadata.get("source_title", "")

    notes, errors = _build_notes(note_type, cards, resolved_source_url, resolved_source_title)
    if errors:
        detail = "; ".join(f"card {err['index']}: {err['message']}" for err in errors)
        raise ValueError(f"Invalid cards: {detail}")
    deduped = _dedup_notes(resolved_note_type, notes)
    if not deduped:
        raise ValueError("No cards to build")

    if output_path:
        target = Path(output_path)
    elif run_dir is not None:
        target = run_dir / f"{safe_filename(deck_name)}.apkg"
    else:
        output_dir = runs_root().parent / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / f"{safe_filename(deck_name)}.apkg"

    build_deck_from_notes(deduped, deck_name, target, resolved_note_type)
    return {"output_path": str(target), "count": len(deduped)}


def list_anki_decks() -> list[str]:
    """List the names of decks in the currently running Anki instance.

    Use this to confirm or choose the target deck name before calling add_cards.
    Requires Anki to be open with the AnkiConnect add-on installed.
    """
    client = AnkiConnectClient()
    result = client.request("deckNames")
    return list(result or [])


def get_config() -> dict[str, Any]:
    """Return the persisted user config from ~/.deck-maker/config.json.

    Known keys: default_deck, native_lang, target_lang.
    """
    return load_config()


def set_config(default_deck: str = "", native_lang: str = "", target_lang: str = "") -> dict[str, Any]:
    """Persist user preferences to ~/.deck-maker/config.json.

    Only non-empty arguments are changed; the rest keep their existing saved value.
    Use this after the user tells you their default deck or language pair, so future
    calls don't need to ask again.

    Args:
        default_deck: Deck name to use when the user doesn't specify one.
        native_lang: The learner's native language (e.g. "Korean").
        target_lang: The language being learned (e.g. "English").

    Returns:
        The full resulting config dict.
    """
    return save_config(
        {
            "default_deck": default_deck,
            "native_lang": native_lang,
            "target_lang": target_lang,
        }
    )


def _read_metadata(run_dir: Path | None) -> dict[str, Any]:
    if run_dir is None:
        return {}
    path = run_dir / "metadata.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _build_notes(
    note_type: str,
    cards: list[dict[str, Any]],
    resolved_source_url: str,
    resolved_source_title: str,
) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    notes: list[dict[str, str]] = []
    errors: list[dict[str, Any]] = []
    default_source = source_field(resolved_source_title, resolved_source_url)

    for index, item in enumerate(cards, start=1):
        if not isinstance(item, dict):
            errors.append({"index": index, "message": "expected object"})
            continue
        try:
            if note_type == "vocab":
                candidate = Candidate.from_dict(
                    item,
                    source_url=resolved_source_url,
                    source_title=resolved_source_title,
                )
                fields = candidate_to_vocab_fields(candidate)
            elif note_type == "basic":
                front = str(item.get("front", "")).strip()
                back = str(item.get("back", "")).strip()
                if not front or not back:
                    raise ValueError("front and back are required")
                fields = {"Front": front, "Back": back, "Source": default_source}
            elif note_type == "cloze":
                text = str(item.get("text", "")).strip()
                if not text:
                    raise ValueError("text is required")
                if "{{c" not in text:
                    raise ValueError("text must contain a cloze marker like {{c1::...}}")
                extra = str(item.get("extra", "")).strip()
                fields = {"Text": text, "Extra": extra, "Source": default_source}
            else:
                raise ValueError(f"unsupported note_type: {note_type}")
        except ValueError as exc:
            errors.append({"index": index, "message": str(exc)})
            continue
        notes.append(fields)
    return notes, errors


def _dedup_notes(note_type: NoteType, notes: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    unique: list[dict[str, str]] = []
    for fields in notes:
        key = normalize_key(fields.get(note_type.dedup_field, ""))
        if key in seen:
            continue
        seen.add(key)
        unique.append(fields)
    return unique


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
mcp.tool()(add_cards)
mcp.tool()(sync_to_anki)
mcp.tool()(build_apkg)
mcp.tool()(list_anki_decks)
mcp.tool()(get_config)
mcp.tool()(set_config)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
