---
name: deck-maker
description: Extract useful English vocabulary, idioms, and phrasal verbs from a YouTube video and add them to an Anki deck. Use when the user shares a YouTube link and wants vocabulary cards, Anki cards, or a word deck from it.
---

# Deck Maker

Turn a YouTube video's subtitles into an Anki vocabulary deck, with the user
reviewing the extracted expressions in chat before anything is written to Anki.

## Workflow

1. Call `prepare_video` with the video URL. Defaults are `sub_langs="en"` and
   `allow_auto_subs=true` — only override these if the user asks for a different
   language or wants to require manual (non-auto-generated) subtitles.
2. Read the `transcript` field of the response and the `extraction_rules` it
   includes. Extract 5-20 vocabulary/idiom/phrasal-verb candidates from the
   transcript, following the selection rules below.
3. Present the candidates to the user as a markdown table with these columns:
   `Expression | 뜻(KO) | Meaning (EN) | Example`. Ask the user to remove or edit
   any entries before syncing.
4. Apply whatever edits/removals the user requests. Do not sync anything the
   user hasn't seen and approved.
5. Call `list_anki_decks` to confirm the target deck exists (or will be created).
   Default deck name is `English` unless the user names a different one. Then
   call `sync_to_anki` with the final, approved candidate list and the
   `video_id` from step 1.
6. Report the result back to the user: how many cards were added vs. updated,
   and the deck name.

`submit_candidates` is optional: call it if you want a `candidates.json` record
of the extraction saved to the run directory before/alongside syncing. It is not
required for the sync to work.

## Selection rules

When choosing which expressions to extract from the transcript:

- Prefer expressions that are actually useful in everyday conversation over
  ones that are merely present in the transcript.
- Use the exact subtitle sentence as the example whenever possible — don't
  paraphrase it.
- Return roughly 5 to 20 candidates. Fewer is fine if the video is short.
- Avoid proper nouns, filler words ("um", "like"), and obvious basic words
  unless the usage is idiomatic (e.g. "look" is boring, "look up to" is not).
- If the subtitles look noisy, auto-generated, or unreliable, prefer returning
  fewer high-confidence candidates over a long noisy list.

### Quality bar

Aim for the level of usefulness in expressions like "stuck in a rut" or "give
it a shot" — phrases a Korean learner of English would genuinely want to add
to their active vocabulary, not just any two-word combination that happens to
appear in the transcript. When in doubt, ask: would a learner actually reuse
this expression in a real conversation?

## Fallback: no MCP tools available

If the `deck-maker` MCP tools are not available, fall back to the CLI via Bash:

```bash
uv run deck-maker prepare <url> --allow-auto-subs
```

This writes `runs/<video-id>/transcript.txt` and `runs/<video-id>/metadata.json`.
Read the transcript, extract candidates the same way as above, then write
`runs/<video-id>/candidates.json` in this shape:

```json
{
  "candidates": [
    {
      "expression": "give it a shot",
      "meaning_ko": "한번 해보다",
      "meaning_en": "to try something",
      "example_from_subtitle": "Just give it a shot."
    }
  ]
}
```

Then review and sync:

```bash
uv run deck-maker review <run_dir> -y
uv run deck-maker sync <run_dir> --anki-deck English
```

## If Anki isn't running

If `sync_to_anki` (or `deck-maker sync`) fails because Anki/AnkiConnect isn't
running, offer to build a standalone `.apkg` file instead: call `build_apkg`
(or run `uv run deck-maker build <run_dir> --deck-name English`), then tell the
user to double-click the resulting `.apkg` file to import it into Anki.
