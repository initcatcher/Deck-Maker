---
name: deck-maker
description: Extract flashcards (vocabulary, Q&A, or cloze/fill-in-the-blank) from a YouTube video, webpage, pasted text, or file, and add them to an Anki deck. Use when the user mentions Anki, flashcards, vocabulary, memorize, or cloze cards.
---

# Deck Maker

Turn any source (YouTube video, webpage, pasted text/conversation, or local file)
into Anki cards, with the user reviewing the extracted cards in chat before
anything is written to Anki. Deck Maker's MCP server handles two things only:
fetching YouTube subtitles (`prepare_video`) and writing cards to Anki
(`add_cards`, `build_apkg`). Everything else -- fetching non-YouTube content,
choosing what to extract, and presenting it for review -- is done by you.

## 1. Figure out the input

- YouTube URL -> call `prepare_video` to get subtitles and a transcript.
- Any other URL -> fetch it yourself (e.g. WebFetch) and read the page content.
- Pasted text or something already in the conversation -> use it directly, no
  fetching needed.
- A file path -> read the file directly.

## 2. Decide the deck

1. If the user names a deck, use it.
2. Otherwise call `get_config` and use `default_deck` if set.
3. Otherwise call `list_anki_decks`, show the user the existing decks, and ask
   which to use (or what new deck to create -- decks that don't exist yet are
   created automatically, no separate step needed). If they'd like it
   remembered, call `set_config(default_deck=...)`.

## 3. Decide the domain and note type

- Language-learning content (vocabulary, idioms, phrasal verbs, grammar in a
  human language) -> `note_type="vocab"`. Figure out target/native language
  from the conversation, or `get_config` (`target_lang`/`native_lang`), or ask.
- Technical material -- syntax, APIs, CLI commands, config flags -> prefer
  `note_type="cloze"`.
- Conceptual explanations, definitions, general facts/trivia -> `note_type="basic"`.

When in doubt, ask the user which type fits, or offer a mix (e.g. cloze for
commands, basic for concept questions) in the same batch as separate
`add_cards` calls per note type.

## 4. Extraction criteria per note type

**vocab** -- same bar as before, now for any language pair:
- Prefer expressions genuinely useful in everyday conversation, not just
  anything that appears in the source.
- Use the exact source sentence as the example whenever possible.
- Return roughly 5-20 candidates; fewer is fine for short sources.
- Skip proper nouns, filler words, and words that aren't idiomatic in context.

**cloze** -- blank out the token the learner would actually have to type or
recall, not a whole sentence. Example:
`std::vector remove last element: {{c1::pop_back()}}`. Multiple blanks in one
card are fine (`{{c1::...}}`, `{{c2::...}}`) when they're tightly related.

**basic** -- one card = one fact. The front should be a question the user
could plausibly ask themselves (self-testable), not a raw statement.

## 5. Review before syncing

Present the extracted cards to the user as a markdown table (columns depend on
note type: vocab = Expression | Meaning | Meaning (target) | Example; cloze =
Text | Extra; basic = Front | Back). Let the user edit or remove entries.
Never call `add_cards` on anything the user hasn't seen and approved.

Once approved, call `add_cards(deck_name, note_type, cards, ...)` with the
final list. Pass `source_url`/`source_title` (or the `video_id` from
`prepare_video`, which backfills them from its metadata) so cards carry a
Source field back to where they came from.

## 6. Report back

Tell the user how many cards were added vs. updated (from `add_cards`'
response), the deck name, and surface any per-card `errors`.

### If Anki isn't running

If `add_cards` fails because Anki/AnkiConnect isn't running, call `build_apkg`
instead (same arguments, plus `note_type`) and tell the user to double-click
the resulting `.apkg` file to import it into Anki.

## CLI fallback (YouTube + vocab only)

If the `deck-maker` MCP tools are not available, fall back to the CLI via
Bash. This path only covers the YouTube-to-vocab workflow:

```bash
uv run deck-maker prepare <url> --allow-auto-subs
```

This writes `runs/<video-id>/transcript.txt` and `runs/<video-id>/metadata.json`.
Read the transcript, extract candidates the same way as the vocab rules above,
then write `runs/<video-id>/candidates.json` in this shape:

```json
{
  "candidates": [
    {
      "expression": "give it a shot",
      "meaning": "한번 해보다",
      "meaning_target": "to try something",
      "example": "Just give it a shot."
    }
  ]
}
```

Then review and sync:

```bash
uv run deck-maker review <run_dir> -y
uv run deck-maker sync <run_dir> --anki-deck English
```

If sync fails because Anki/AnkiConnect isn't running, build a standalone
`.apkg` instead:

```bash
uv run deck-maker build <run_dir> --deck-name English
```
