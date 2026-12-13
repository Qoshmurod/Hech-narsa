# Yangi Alifbo Bot

A Telegram bot that rewrites Uzbek text from the old Latin or the Cyrillic alphabet into the new Uzbek Latin alphabet:

| Old Latin | Cyrillic | New |
|---|---|---|
| oʻ | ў | **ö** |
| gʻ | ғ | **ğ** |
| sh | ш | **ş** |
| ch | ч | **ç** |
| ng | нг | ng (unchanged) |

Cyrillic is converted letter by letter with the usual rules: `е` → `ye` at the start of a word or after a vowel, `ц` → `s` / `ts`, `ъ` → `ʼ` (dropped before `е ё ю я` in Russian loans: `объект` → `obyekt`), `ь` is dropped.

## Features

- **Text** — send any text, get it back in the new alphabet. Long results are split into several messages.
- **Files** — formatting is kept:
  - `.docx`, `.pptx`, `.xlsx` — only the text inside the file is rewritten (bold, tables, headers/footers, footnotes, comments, speaker notes, cell formulas and numbers all stay as they were). A letter split between two formatting runs (`Tos`|`hkent`) is still recognised.
  - `.doc`, `.rtf`, `.odt`, `.xls`, `.ods`, `.ppt`, `.odp` — converted through LibreOffice and returned in the same format.
  - `.txt`, `.md`, `.csv`, `.html`, `.srt`, `.vtt`, `.ass` — HTML tags, `<script>`/`<style>`, subtitle timecodes and styling, and Markdown code are left alone. Old Windows Cyrillic (cp1251) files are detected; the result is UTF-8.
  - The file name is converted too.
- **Times New Roman, 14 pt button** — under every converted Word document (`.docx`, `.doc`, `.rtf`, `.odt`) the bot offers a button that sets all text to Times New Roman, 14 pt (body, headings, tables, headers/footers, footnotes) and sends the file again. Bold, italics and the rest of the formatting stay; symbol fonts (Wingdings, Symbol) are left alone. Without pressing it the original fonts are kept. Buttons are remembered in memory, so after a bot restart older buttons ask for the file again.
- **`/hisob text`** — number of characters (with and without spaces), words and sentences. Also works as a reply to any message.
- **Inline mode** — type `@your_bot text` in any chat.

URLs, e-mail addresses and `@mentions` are never changed. The tutuq belgisi `ʼ` (U+02BC) is kept; `ʻ ‘ ' ’ \`` after `o`/`g` are read as `oʻ`/`gʻ`.

Not supported: PDF and images (their layout cannot be kept when the text changes).

## Running

1. Create a bot with [@BotFather](https://t.me/BotFather) and copy its token.
2. To use inline mode, send `/setinline` to @BotFather and choose the bot.
3. Start it:

```bash
cp .env.example .env   # put the token in BOT_TOKEN
docker compose up -d --build
```

Without Docker (Python 3.11+; LibreOffice is needed only for `.doc`, `.xls`, `.ppt`, `.rtf` and OpenDocument):

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
BOT_TOKEN=... python -m bot
```

| Variable | Default | Meaning |
|---|---|---|
| `BOT_TOKEN` | — | Bot token (required) |
| `MAX_FILE_MB` | `20` | Largest accepted file. Telegram's cloud Bot API does not let bots download more than 20 MB. |
| `LOG_LEVEL` | `INFO` | Python logging level |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The `.doc` round-trip test is skipped when LibreOffice is not installed.

## Layout

```
bot/
  translit.py   # the converter and /hisob statistics
  files.py      # file formats
  fonts.py      # the Times New Roman 14 pt button
  handlers.py   # Telegram handlers
  texts.py      # bot messages
  config.py     # environment variables
  __main__.py   # entry point: python -m bot
tests/
```
