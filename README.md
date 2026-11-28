# ZIP Report Bot

A Telegram bot that packs documents — meeting minutes, Excel reports and any other files — into a single ZIP archive, with every file named the way the user wants.

## How it works

1. `/start` — the bot greets the user and asks what help is needed.
2. **📦 Yangi ZIP yaratish** — the user names the ZIP (e.g. `2026 Noyabr oylik hisobot`).
3. The user sends files one at a time. After each file the bot asks what it should be called inside the ZIP:
   - the original extension (`.docx`, `.xlsx`, ...) is added automatically;
   - a slash puts the file in a folder: `Bayonnomalar/Noyabr bayoni`;
   - **📎 Asl nomini qoldirish** keeps the original file name.
4. **📋 Ro'yxat** shows the contents and lets the user remove files; **✅ ZIPni yaratish** builds the archive and sends it back.
5. **📂 Mening ZIP arxivlarim** lists previously created archives and re-sends any of them.

Example result:

```
2026 Noyabr oylik hisobot.zip
├── Bayonnomalar/Noyabr yig'ilish bayoni.docx
├── Moliyaviy hisobot.xlsx
└── Kadrlar hisoboti.xlsx
```

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env   # then put your @BotFather token into BOT_TOKEN
python -m bot
```

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | yes | Bot token from @BotFather |
| `ALLOWED_USERS` | no | Comma-separated Telegram user IDs allowed to use the bot; empty means everyone |
| `DATA_DIR` | no | Storage folder for uploads and archives (default `data`) |

## Limits

- Telegram lets bots download files up to **20 MB** and send files up to **50 MB**.
- An unfinished session is kept in memory, so it is lost if the bot restarts; finished archives are stored on disk in `DATA_DIR/archives/<user id>/`.

## Tests

```bash
pip install pytest
python -m pytest
```
