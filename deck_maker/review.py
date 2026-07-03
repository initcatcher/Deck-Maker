from __future__ import annotations

from .candidates import Candidate


def review_candidates(candidates: list[Candidate], interactive: bool = True) -> list[Candidate]:
    if not interactive:
        return candidates

    approved: list[Candidate] = []
    for index, candidate in enumerate(candidates, start=1):
        _print_candidate(index, len(candidates), candidate)
        while True:
            choice = input("[a]pprove, [r]eject, [q]uit: ").strip().lower() or "a"
            if choice in {"a", "approve"}:
                approved.append(candidate)
                break
            if choice in {"r", "reject"}:
                break
            if choice in {"q", "quit"}:
                return approved
    return approved


def _print_candidate(index: int, total: int, candidate: Candidate) -> None:
    print()
    print(f"{index}/{total} {candidate.expression}")
    print(f"Meaning: {candidate.meaning}")
    if candidate.meaning_target:
        print(f"Meaning (target): {candidate.meaning_target}")
    print(f"Example: {candidate.example}")
