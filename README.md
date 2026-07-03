# Deck Maker

Turn a YouTube video into an Anki vocabulary deck. Deck Maker downloads the
video's subtitles, normalizes them into a transcript, extracts useful English
vocabulary/idioms/phrasal verbs, and syncs the reviewed candidates straight
into a running Anki deck (or builds a standalone `.apkg` file).

There are three ways to use it: as a Claude Code plugin (skill + MCP server,
recommended), as an MCP server in Claude Desktop or another MCP client, or as
a standalone CLI.

## Installation

### (a) Claude Code plugin (recommended)

```
/plugin marketplace add initcatcher/Deck-Maker
```

Then install the `deck-maker` plugin from that marketplace. This registers
both the workflow skill and the MCP server in one step — just share a
YouTube link and ask for an Anki deck. Requires [`uv`](https://docs.astral.sh/uv/)
to be installed on your machine (the plugin runs `uv run` from the cloned
plugin directory, so no separate install step is needed).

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

## MCP tools

The MCP server (`deck_maker/mcp_server.py`, entry point `deck-maker-mcp`)
exposes five tools:

| Tool | What it does |
|---|---|
| `prepare_video` | Downloads subtitles for a YouTube URL and returns the transcript plus extraction rules. |
| `submit_candidates` | Optionally persists extracted candidates to disk as `candidates.json` for the run's artifact trail. |
| `sync_to_anki` | Syncs user-approved candidates into a running Anki deck via AnkiConnect (added/updated counts). |
| `build_apkg` | Builds a standalone `.apkg` file — a fallback for when Anki/AnkiConnect isn't running. |
| `list_anki_decks` | Lists existing Anki deck names, to help confirm/choose a sync target. |

## How the Claude flow works

Claude calls `prepare_video` with the video URL, reads the returned transcript,
and extracts candidate expressions following the selection rules. It then
presents the candidates to you in chat as a table so you can remove or edit
entries before anything touches Anki. Once you approve the list, Claude calls
`sync_to_anki` (or `build_apkg` if Anki isn't running) and reports back how
many cards were added or updated.

## Candidate JSON

```json
{
  "candidates": [
    {
      "expression": "pay off",
      "meaning_ko": "성과를 내다",
      "meaning_en": "to produce a good result",
      "example_from_subtitle": "All that practice paid off."
    }
  ]
}
```

The generated Anki card uses `expression` as the question. The answer shows
`meaning_ko`, `meaning_en`, and `example_from_subtitle`.

## Requirements

- Python 3.13+
- [`uv`](https://docs.astral.sh/uv/)
- Anki with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on
  installed, for live syncing (not required if you only build `.apkg` files).

## Tests

```bash
uv run pytest
```
