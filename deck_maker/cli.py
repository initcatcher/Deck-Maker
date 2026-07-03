from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .anki import build_deck
from .anki_connect import ANKI_CONNECT_URL, AnkiConnectClient, sync_candidates_to_anki
from .candidates import load_candidates, remove_duplicates, write_candidates
from .paths import default_run_dir
from .prompt import write_prompt
from .review import review_candidates
from .subtitles import download_subtitles
from .transcript import parse_subtitle_file, write_transcript


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "-e":
        if len(argv) < 2:
            raise SystemExit("deck-maker: error: -e requires a YouTube URL\n")
        argv = [
            "run",
            argv[1],
            "--deck-name",
            "English",
            "--sub-langs",
            "en",
            "--anki-deck",
            "English",
            "--sync-anki",
            "--allow-auto-subs",
            *argv[2:],
        ]
    commands = {"prepare", "review", "build", "sync", "run", "-h", "--help"}
    if argv and argv[0] not in commands:
        argv.insert(0, "run")
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (RuntimeError, ValueError) as exc:
        parser.exit(1, f"deck-maker: error: {exc}\n")


def prepare(args: argparse.Namespace) -> int:
    run_dir = _run_dir(args)
    result = download_subtitles(
        args.url,
        run_dir,
        _split_langs(args.sub_langs),
        allow_auto_subs=args.allow_auto_subs,
    )
    chunks = parse_subtitle_file(result.subtitle_path)
    if not chunks:
        raise RuntimeError(f"No transcript text could be parsed from {result.subtitle_path}")

    transcript_path = run_dir / "transcript.txt"
    prompt_path = run_dir / "extract_prompt.md"
    metadata_path = run_dir / "metadata.json"
    write_transcript(chunks, transcript_path)
    write_prompt(prompt_path, args.url, result.title)
    metadata_path.write_text(
        json.dumps(
            {
                "source_url": args.url,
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
    print(f"Run directory: {run_dir}")
    print(f"Transcript: {transcript_path}")
    print(f"Prompt: {prompt_path}")
    print(f"Next: fill {run_dir / 'candidates.json'} and run `uv run deck-maker review {run_dir}`")
    return 0


def review(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    metadata = _metadata(run_dir)
    candidates_path = Path(args.candidates or run_dir / "candidates.json")
    candidates = remove_duplicates(
        load_candidates(
            candidates_path,
            source_url=metadata.get("source_url", ""),
            source_title=metadata.get("source_title", ""),
        )
    )
    if not candidates:
        raise RuntimeError("Candidate list is empty")

    approved = review_candidates(candidates, interactive=not args.yes)
    if not approved:
        raise RuntimeError("No candidates approved")
    approved_path = run_dir / "approved.json"
    write_candidates(approved_path, approved)
    print(f"Approved candidates: {approved_path}")
    return 0


def build(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    metadata = _metadata(run_dir)
    approved_path = Path(args.approved or run_dir / "approved.json")
    approved = load_candidates(
        approved_path,
        source_url=metadata.get("source_url", ""),
        source_title=metadata.get("source_title", ""),
    )
    output_path = Path(args.output or run_dir / f"{_safe_filename(args.deck_name)}.apkg")
    build_deck(approved, args.deck_name, output_path)
    print(f"Anki package: {output_path}")
    return 0


def sync(args: argparse.Namespace) -> int:
    run_dir = Path(args.run_dir)
    metadata = _metadata(run_dir)
    approved_path = Path(args.approved or run_dir / "approved.json")
    approved = load_candidates(
        approved_path,
        source_url=metadata.get("source_url", ""),
        source_title=metadata.get("source_title", ""),
    )
    result = sync_candidates_to_anki(
        approved,
        args.anki_deck,
        client=AnkiConnectClient(args.anki_connect_url),
    )
    print(
        f"Synced to Anki deck `{result.deck_name}`: "
        f"{result.added} added, {result.updated} updated, {result.total} total"
    )
    return 0


def run(args: argparse.Namespace) -> int:
    prepare(args)
    run_dir = _run_dir(args)
    candidates_path = run_dir / "candidates.json"
    if not candidates_path.exists():
        print(f"Paused: create {candidates_path} from {run_dir / 'extract_prompt.md'} before review/build.")
        return 0
    review_args = argparse.Namespace(run_dir=run_dir, candidates=None, yes=args.yes)
    review(review_args)
    if args.sync_anki:
        sync_args = argparse.Namespace(
            run_dir=run_dir,
            approved=None,
            anki_deck=args.anki_deck or args.deck_name,
            anki_connect_url=args.anki_connect_url,
        )
        return sync(sync_args)
    build_args = argparse.Namespace(
        run_dir=run_dir,
        approved=None,
        deck_name=args.deck_name,
        output=args.output,
    )
    return build(build_args)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="deck-maker")
    subparsers = parser.add_subparsers(dest="command", required=True)

    prepare_parser = subparsers.add_parser("prepare", help="download subtitles and write transcript/prompt files")
    _add_prepare_args(prepare_parser)
    prepare_parser.set_defaults(func=prepare)

    review_parser = subparsers.add_parser("review", help="review candidates.json and write approved.json")
    review_parser.add_argument("run_dir")
    review_parser.add_argument("--candidates")
    review_parser.add_argument("-y", "--yes", action="store_true", help="approve all candidates non-interactively")
    review_parser.set_defaults(func=review)

    build_parser = subparsers.add_parser("build", help="build an .apkg from approved.json")
    build_parser.add_argument("run_dir")
    build_parser.add_argument("--approved")
    build_parser.add_argument("--deck-name", required=True)
    build_parser.add_argument("--output")
    build_parser.set_defaults(func=build)

    sync_parser = subparsers.add_parser("sync", help="sync approved.json directly into a running Anki deck")
    sync_parser.add_argument("run_dir")
    sync_parser.add_argument("--approved")
    sync_parser.add_argument("--anki-deck", default="English")
    sync_parser.add_argument("--anki-connect-url", default=ANKI_CONNECT_URL)
    sync_parser.set_defaults(func=sync)

    run_parser = subparsers.add_parser("run", help="prepare, then review/build if candidates.json exists")
    _add_prepare_args(run_parser)
    run_parser.add_argument("--deck-name", required=True)
    run_parser.add_argument("--output")
    run_parser.add_argument("--sync-anki", action="store_true", help="sync approved cards to Anki instead of writing .apkg")
    run_parser.add_argument("--anki-deck", default="English")
    run_parser.add_argument("--anki-connect-url", default=ANKI_CONNECT_URL)
    run_parser.add_argument("-y", "--yes", action="store_true", help="approve all candidates when candidates.json exists")
    run_parser.set_defaults(func=run)

    return parser


def _add_prepare_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("url", nargs="?")
    parser.add_argument("--run-base", default="runs")
    parser.add_argument("--run-dir")
    parser.add_argument("--sub-langs", default="en", help="comma-separated subtitle languages, default: en")
    parser.add_argument("--allow-auto-subs", action="store_true")


def _run_dir(args: argparse.Namespace) -> Path:
    if args.run_dir:
        return Path(args.run_dir)
    if not args.url:
        raise RuntimeError("URL is required")
    return default_run_dir(Path(args.run_base), args.url)


def _metadata(run_dir: Path) -> dict[str, str]:
    path = run_dir / "metadata.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _split_langs(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


def _safe_filename(value: str) -> str:
    return "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in value).strip("-") or "deck"
