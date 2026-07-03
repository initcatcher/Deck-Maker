# Deck Maker

Turn a YouTube video, webpage, pasted text, or file into Anki cards. Deck
Maker downloads YouTube subtitles and normalizes them into a transcript (other
sources are fetched by Claude itself), extracts useful vocabulary, Q&A, or
cloze/fill-in-the-blank cards, and syncs the reviewed cards straight into a
running Anki deck (or builds a standalone `.apkg` file).

There are three ways to use it: as a Claude Code plugin (skill + MCP server,
recommended), as an MCP server in Claude Desktop or another MCP client, or as
a standalone CLI.

## Installation

### (a) Claude Code plugin (recommended)

```
/plugin marketplace add initcatcher/Deck-Maker
```

Then install the `deck-maker` plugin from that marketplace. This registers
both the workflow skill and the MCP server in one step -- just share a
YouTube link, webpage, text, or file and ask for Anki cards. Requires
[`uv`](https://docs.astral.sh/uv/) to be installed on your machine (the
plugin runs `uv run` from the cloned plugin directory, so no separate install
step is needed).

### (b) Claude Desktop / other MCP clients

Add this to your MCP client's configuration:

```json
{
  "mcpServers": {
    "deck-maker": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/initcatcher/Deck-Maker", "deck-maker-mcp"]
    }
  }
}
```

This runs the MCP server directly from GitHub via `uvx`, with no local clone
required. You'll still want to give the client the workflow guidance from
`skills/deck-maker/SKILL.md` (Claude Desktop doesn't load skills automatically).

### (c) Standalone CLI

The CLI only covers the YouTube-to-vocab workflow (see the card-type table
below for the other note types, which currently require the MCP tools).

```bash
uv sync
uv run deck-maker "https://www.youtube.com/watch?v=..." --deck-name "English YouTube"
```

To sync approved cards directly into the running Anki app's `English` deck:

```bash
uv run deck-maker -e "https://www.youtube.com/watch?v=..."
```

`-e` means English: it uses English subtitles, writes run artifacts, and syncs
approved cards to the Anki deck named `English` through AnkiConnect. Anki must be
open and the AnkiConnect add-on must be installed.

If `candidates.json` does not exist yet, the command pauses after writing:

- `runs/<video-id>/transcript.txt`
- `runs/<video-id>/extract_prompt.md`
- `runs/<video-id>/metadata.json`

Then fill `runs/<video-id>/candidates.json` and continue:

```bash
uv run deck-maker review runs/<video-id>
uv run deck-maker build runs/<video-id> --deck-name "English YouTube"
```

Or sync the approved cards to Anki instead of creating an `.apkg`:

```bash
uv run deck-maker sync runs/<video-id> --anki-deck English
```

Auto captions are blocked by default because noisy captions make bad cards. Enable them explicitly:

```bash
uv run deck-maker "https://www.youtube.com/watch?v=..." --deck-name "English YouTube" --allow-auto-subs
```

## Card types

Deck Maker ships three Anki note types, chosen by `note_type` when calling
`add_cards`/`build_apkg`:

| note_type | Anki fields | Use for | Dedup key |
|---|---|---|---|
| `vocab` | Expression, Meaning, MeaningTarget, Example, Source | Vocabulary, idioms, phrasal verbs in any language pair | Expression |
| `basic` | Front, Back, Source | Q&A, definitions, general facts | Front |
| `cloze` | Text, Extra, Source | Fill-in-the-blank -- syntax, commands, anything better recalled than defined | Text |

`MeaningTarget` and `Extra`/`Source` are only shown on the back of the card
when non-empty. Deck Maker's own Anki note types are used instead of Anki's
built-in Basic/Cloze because the built-in model names are localized per Anki
install language and can't be relied on.

**Relationship to v1 cards**: v0.1.0 wrote notes under a model named
`Deck Maker Vocabulary`. Those old notes still work in Anki, but the v0.2.0
dedup logic only matches against the new `Deck Maker Vocabulary v2` model --
re-running a sync will not detect or update your ~10 old v1 cards as
duplicates (they'll simply be left alone).

## Input sources

| Source | How it's fetched |
|---|---|
| YouTube URL | `prepare_video` (MCP tool) downloads and normalizes subtitles |
| Other webpage | Claude fetches it directly (e.g. WebFetch) |
| Pasted text / conversation | Used as-is, no fetching |
| Local file | Claude reads it directly |

## Config

`get_config`/`set_config` persist preferences to `~/.deck-maker/config.json`
(override the base directory with the `DECK_MAKER_HOME` env var):

| Key | Meaning |
|---|---|
| `default_deck` | Deck name to use when the user doesn't specify one |
| `native_lang` | The learner's native language (default: Korean) |
| `target_lang` | The language being learned (default: English) |

## MCP tools

The MCP server (`deck_maker/mcp_server.py`, entry point `deck-maker-mcp`)
exposes seven tools:

| Tool | What it does |
|---|---|
| `prepare_video` | Downloads subtitles for a YouTube URL and returns the transcript plus language-aware extraction rules. |
| `add_cards` | Adds user-approved cards (vocab/basic/cloze) to a running Anki deck via AnkiConnect (added/updated counts, per-card errors). |
| `sync_to_anki` | Backward-compatible wrapper around `add_cards(note_type="vocab", ...)`. |
| `build_apkg` | Builds a standalone `.apkg` file for any note type -- a fallback for when Anki/AnkiConnect isn't running. |
| `list_anki_decks` | Lists existing Anki deck names, to help confirm/choose a sync target. |
| `get_config` | Returns saved preferences (`default_deck`, `native_lang`, `target_lang`). |
| `set_config` | Persists preferences so future calls don't need to ask again. |

## How the Claude flow works

Claude figures out the input source, fetches/reads it, extracts candidate
cards following the type-specific selection rules, and presents them to you
in chat as a table so you can remove or edit entries before anything touches
Anki. Once you approve the list, Claude calls `add_cards` (or `build_apkg` if
Anki isn't running) and reports back how many cards were added or updated.

## Candidate JSON (vocab)

```json
{
  "candidates": [
    {
      "expression": "pay off",
      "meaning": "성과를 내다",
      "meaning_target": "to produce a good result",
      "example": "All that practice paid off."
    }
  ]
}
```

The generated Anki card uses `expression` as the question. The answer shows
`meaning`, `meaning_target` (if present), and `example`. The legacy field
names `meaning_ko`/`meaning_en`/`example_from_subtitle` are still accepted as
aliases for `meaning`/`meaning_target`/`example`, so old `candidates.json`
files keep loading.

## Requirements

- Python 3.13+
- [`uv`](https://docs.astral.sh/uv/)
- Anki with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on
  installed, for live syncing (not required if you only build `.apkg` files).

## Tests

```bash
uv run pytest
```
