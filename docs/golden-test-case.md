# Golden Test Case

Use this video as the first end-to-end target for v1.

- Title: Try something new for 30 days - Matt Cutts
- YouTube URL: https://www.youtube.com/watch?v=UNP03fDSj1U
- TED-Ed lesson: https://ed.ted.com/lessons/try-something-new-for-30-days-matt-cutts
- Expected deck name: English YouTube - Matt Cutts 30 Days
- Subtitle language: English

## Candidate Expressions

These are the initial expected expressions worth checking against `candidates.json`.

1. stuck in a rut
2. follow in the footsteps of
3. it turns out
4. flying by
5. desk-dwelling
6. ended up
7. from scratch
8. sleep-deprived
9. sustainable changes
10. give it a shot

## Smoke Flow

```bash
uv run deck-maker "https://www.youtube.com/watch?v=UNP03fDSj1U" --deck-name "English YouTube - Matt Cutts 30 Days" --allow-auto-subs
```

After `runs/UNP03fDSj1U/extract_prompt.md` is used to create `candidates.json`:

```bash
uv run deck-maker review runs/UNP03fDSj1U
uv run deck-maker build runs/UNP03fDSj1U --deck-name "English YouTube - Matt Cutts 30 Days"
```
