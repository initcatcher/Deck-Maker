# Image generation prompts

Prompts for generating Deck Maker's visual assets with an AI image model
(Midjourney, DALL-E, Ideogram, etc.). The current README banner is a
hand-made SVG at `docs/assets/banner.svg`; replace it with a generated image
by saving to `docs/assets/banner.png` and updating the README `<img>` tags.

## 1. README hero banner (wide, ~1280×340)

> Modern flat vector illustration, wide banner format. On the left, a glowing
> YouTube play button dissolves into a stream of floating white flashcards
> flying to the right. Each flashcard shows a hint of content: a bold English
> phrase, a fill-in-the-blank code snippet, a question mark. The cards land in
> a neat organized stack next to a dark-blue star (Anki logo shape, abstract,
> not the trademarked logo). In the middle of the stream, a subtle friendly
> AI spark/orb guides the cards. Dark navy background (#0B1220) with a soft
> gradient to deep blue, dotted grid texture, accent colors periwinkle blue
> (#7C9CFF) and mint green (#57D9A3). Clean, minimal, high contrast,
> professional developer-tool aesthetic, no text, no watermark.

## 2. GitHub social preview (1280×640, Settings → Social preview)

> Flat vector illustration for a social media card, 2:1 ratio. Center
> composition: a smartphone or laptop screen playing a video on the left,
> an elegant arrow of small glowing particles flowing into three white
> flashcards fanned out on the right — one showing a foreign word, one a
> cloze deletion (a sentence with a highlighted blank), one a Q&A card.
> Dark navy gradient background, periwinkle (#7C9CFF) and mint (#57D9A3)
> accents, soft long shadows under the cards, subtle sparkles. Minimal,
> crisp, roomy margins so the GitHub avatar overlay doesn't cover anything
> important. No text, no logos, no watermark.

## 3. Optional: demo GIF (better than any static image)

Record the real thing — it converts stars better than illustrations:

1. `asciinema` or a screen recorder on a Claude Code session
2. Paste a YouTube link → candidate table appears → "drop #3" → sync → Anki
   deck refreshes with the new cards
3. Keep it under 30 seconds, save as `docs/assets/demo.gif`, embed right
   below the badges in README.md

## Notes

- Generate at 2x and downscale for sharpness.
- The social preview must be uploaded manually: repo → Settings → General →
  Social preview → Upload an image.
- Keep text out of generated images (models garble it); the README supplies
  the words.
