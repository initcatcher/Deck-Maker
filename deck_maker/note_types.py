from __future__ import annotations

from dataclasses import dataclass

CSS = """
.card { font-family: -apple-system, BlinkMacSystemFont, sans-serif; font-size: 20px; text-align: left; color: #111; background: #fff; }
h2 { font-size: 28px; margin-bottom: 16px; }
.source { font-size: 14px; color: #888; }
"""

SOURCE_HTML = '{{#Source}}<p class="source">{{Source}}</p>{{/Source}}'


@dataclass(frozen=True)
class NoteType:
    key: str
    model_name: str
    fields: list[str]
    dedup_field: str
    is_cloze: bool
    model_id: int
    # genanki-style templates: list of {"name", "qfmt", "afmt"}
    card_templates: list[dict[str, str]]
    css: str


_VOCAB = NoteType(
    key="vocab",
    model_name="Deck Maker Vocabulary v2",
    fields=["Expression", "Meaning", "MeaningTarget", "Example", "Source"],
    dedup_field="Expression",
    is_cloze=False,
    model_id=460076536,
    card_templates=[
        {
            "name": "Expression",
            "qfmt": "<h2>{{Expression}}</h2>",
            "afmt": (
                "{{FrontSide}}<hr>"
                "<p><b>Meaning</b>: {{Meaning}}</p>"
                "{{#MeaningTarget}}<p><b>Meaning (target language)</b>: {{MeaningTarget}}</p>{{/MeaningTarget}}"
                "<p><b>Example</b>: {{Example}}</p>"
                + SOURCE_HTML
            ),
        }
    ],
    css=CSS,
)

_BASIC = NoteType(
    key="basic",
    model_name="Deck Maker Basic",
    fields=["Front", "Back", "Source"],
    dedup_field="Front",
    is_cloze=False,
    model_id=1262227936,
    card_templates=[
        {
            "name": "Card 1",
            "qfmt": "{{Front}}",
            "afmt": "{{FrontSide}}<hr>{{Back}}" + SOURCE_HTML,
        }
    ],
    css=CSS,
)

_CLOZE = NoteType(
    key="cloze",
    model_name="Deck Maker Cloze",
    fields=["Text", "Extra", "Source"],
    dedup_field="Text",
    is_cloze=True,
    model_id=3390230503,
    card_templates=[
        {
            "name": "Cloze",
            "qfmt": "{{cloze:Text}}",
            "afmt": (
                "{{cloze:Text}}"
                '{{#Extra}}<hr><p class="extra">{{Extra}}</p>{{/Extra}}'
                + SOURCE_HTML
            ),
        }
    ],
    css=CSS,
)

NOTE_TYPES: dict[str, NoteType] = {
    "vocab": _VOCAB,
    "basic": _BASIC,
    "cloze": _CLOZE,
}
