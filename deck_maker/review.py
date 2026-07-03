from __future__ import annotations

from dataclasses import replace

from .candidates import Candidate


def review_candidates(candidates: list[Candidate], interactive: bool = True) -> list[Candidate]:
    if not interactive:
        return candidates

    approved: list[Candidate] = []
    for index, candidate in enumerate(candidates, start=1):
        _print_candidate(index, len(candidates), candidate)
        while True:
            choice = input("[a]pprove, [r]eject, [e]dit, [q]uit: ").strip().lower() or "a"
            if choice in {"a", "approve"}:
                approved.append(candidate)
                break
            if choice in {"r", "reject"}:
                break
            if choice in {"e", "edit"}:
                candidate = _edit_candidate(candidate)
                _print_candidate(index, len(candidates), candidate)
                continue
            if choice in {"q", "quit"}:
                return approved
    return approved


def _print_candidate(index: int, total: int, candidate: Candidate) -> None:
    print()
    print(f"{index}/{total} {candidate.expression} ({candidate.confidence:.2f}, {candidate.difficulty})")
    print(f"KO: {candidate.meaning_ko}")
    print(f"EN: {candidate.meaning_en}")
    print(f"Subtitle: {candidate.example_from_subtitle}")
    if candidate.context_note:
        print(f"Context: {candidate.context_note}")


def _edit_candidate(candidate: Candidate) -> Candidate:
    updates = {}
    for field_name in ["expression", "meaning_ko", "meaning_en", "example_from_subtitle", "context_note"]:
        current = getattr(candidate, field_name)
        value = input(f"{field_name} [{current}]: ").strip()
        if value:
            updates[field_name] = value
    return replace(candidate, **updates)
