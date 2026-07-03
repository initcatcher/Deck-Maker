<div align="center">

<img src="docs/assets/banner.svg" alt="Deck Maker — YouTube to Claude to Anki flashcards" width="100%"/>

# Deck Maker

[English](README.md) | **한국어**

</div>

유튜브 영상, 웹페이지, 텍스트에서 외울 만한 내용을 뽑아 **Anki 카드로 자동으로 만들어 주는 도구**입니다.

Claude에게 이렇게 말하면 끝납니다:

> "이 영상에서 영어 표현 뽑아서 Anki에 넣어줘 https://www.youtube.com/watch?v=..."

Claude가 자막을 내려받아 유용한 표현을 골라 표로 보여주고, 여러분이 확인하면 Anki 덱에 카드가 들어갑니다. 영어뿐 아니라 중국어 같은 다른 언어, 그리고 C++ 문법·리눅스 명령어 같은 **어학 밖 암기**에도 쓸 수 있습니다.

---

## 1. 준비물 (처음 한 번만)

### ① Anki 설치

[apps.ankiweb.net](https://apps.ankiweb.net/)에서 Anki를 내려받아 설치합니다.

### ② AnkiConnect 애드온 설치

Anki가 외부 프로그램과 통신하게 해 주는 부가기능입니다.

1. Anki 실행 → 메뉴에서 **도구 → 부가기능 → 부가기능 받기**
2. 코드 입력란에 `2055492159` 입력 → 확인
3. Anki 재시작

### ③ uv 설치

Python 실행 도구입니다. 터미널에 아래 한 줄을 붙여넣으세요:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

---

## 2. 설치

### Claude Code에서 쓰기 (추천 — 제일 쉬움)

Claude Code 안에서 아래 두 단계면 끝납니다:

```
/plugin marketplace add initcatcher/Deck-Maker
```

그다음 `/plugin` 메뉴에서 `deck-maker` 플러그인을 설치하세요. 스킬과 MCP 서버가 한 번에 등록됩니다.

### Claude Desktop 등 다른 앱에서 쓰기

MCP 설정 파일에 아래를 추가하세요 (Claude Desktop: 설정 → 개발자 → 설정 편집):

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

---

## 3. 사용법

**Anki를 켜 둔 상태**에서 Claude에게 자연스럽게 부탁하면 됩니다.

| 하고 싶은 것 | 이렇게 말하세요 |
|---|---|
| 유튜브 영어 표현 암기 | "이 영상에서 영어 표현 뽑아서 Anki에 넣어줘 (링크)" |
| 중국어 등 다른 언어 | "이 중국어 영상에서 단어 뽑아줘. 뜻은 한국어로 (링크)" |
| 웹페이지·문서로 공부 | "이 페이지 내용으로 Anki 암기 카드 만들어줘 (링크)" |
| 프로그래밍·명령어 암기 | "방금 배운 리눅스 명령어들 빈칸 카드로 Anki에 넣어줘" |

흐름은 항상 같습니다:

1. Claude가 내용을 읽고 카드 후보를 **표로 보여줍니다**
2. 빼고 싶은 것, 고치고 싶은 것을 말하세요 ("3번 빼줘", "2번 뜻 바꿔줘")
3. 확인하면 Anki 덱에 저장됩니다 (덱이 없으면 자동으로 만들어집니다)

처음 쓸 때 어느 덱에 넣을지 물어보고, 선택을 기억해 두므로 다음부터는 묻지 않습니다.

### 카드 종류 (자동으로 골라줌)

| 종류 | 카드 모양 | 이런 것에 |
|---|---|---|
| 어휘 (vocab) | 앞: 표현 / 뒤: 뜻·예문 | 단어, 숙어, 구동사 |
| 문답 (basic) | 앞: 질문 / 뒤: 답 | 개념, 정의, 일반 지식 |
| 빈칸 (cloze) | 문장 속 빈칸 채우기 | 문법, 명령어, 코드 |

---

## 4. 문제가 생기면

| 증상 | 해결 |
|---|---|
| "Cannot connect to AnkiConnect" 오류 | Anki가 켜져 있는지, AnkiConnect 애드온이 설치됐는지 확인 (위 준비물 ①②) |
| Anki를 못 켜는 상황 | "apkg 파일로 만들어줘"라고 하면 `.apkg` 파일을 만들어 줍니다. 더블클릭하면 Anki로 들어갑니다 |
| 영상에 자막이 없다고 나옴 | 자동 생성 자막을 쓰도록 기본 설정되어 있지만, 그래도 안 되면 그 영상에는 자막이 없는 것입니다 |
| 예전(v0.1.0)에 만든 카드 | 그대로 잘 작동하지만, 새 카드와는 별개 모델이라 중복 검사 대상에서 제외됩니다 |

---

## 5. 자세한 정보 (개발자용)

### MCP 도구 6개

| 도구 | 역할 |
|---|---|
| `prepare_video` | 유튜브 자막을 내려받아 대본과 (언어쌍에 맞춘) 추출 규칙을 반환 |
| `add_cards` | 검토 완료된 카드(vocab/basic/cloze)를 AnkiConnect로 덱에 추가/갱신 |
| `build_apkg` | Anki가 꺼져 있을 때의 대안 — 독립 `.apkg` 파일 생성 |
| `list_anki_decks` | 현재 Anki의 덱 목록 조회 |
| `get_config` / `set_config` | 기본 덱·언어 설정을 `~/.deck-maker/config.json`에 저장/조회 |

설정 키: `default_deck`(기본 덱), `native_lang`(모국어, 기본 Korean), `target_lang`(학습 언어, 기본 English). 저장 위치는 `DECK_MAKER_HOME` 환경변수로 바꿀 수 있습니다.

### CLI (유튜브 → 어휘 카드 전용)

```bash
uv sync
uv run deck-maker -e "https://www.youtube.com/watch?v=..."   # English 덱으로 바로 동기화
```

`candidates.json`이 없으면 `runs/<video-id>/`에 대본과 프롬프트만 쓰고 멈춥니다.
파일을 채운 뒤 `uv run deck-maker review <run_dir>` → `uv run deck-maker sync <run_dir> --anki-deck English` 순서로 진행하세요.

### 어휘 카드 JSON 형식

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

`meaning_target`은 선택입니다. 구버전 필드명(`meaning_ko`/`meaning_en`/`example_from_subtitle`)도 그대로 읽힙니다.

### 테스트

```bash
uv run pytest
```

### 요구사항

Python 3.13+, [uv](https://docs.astral.sh/uv/), Anki + [AnkiConnect](https://ankiweb.net/shared/info/2055492159) (라이브 동기화용 — `.apkg`만 만들 거면 불필요)
