# ZIP Report Bot

A Telegram bot that packs documents — meeting minutes, Excel reports and any other files — into a single ZIP archive, with every file named the way the user wants.

## Features

**Create a ZIP**
1. `/start` — the bot greets the user and asks what help is needed.
2. **📦 Yangi ZIP yaratish** — the user names the ZIP (e.g. `2026 Noyabr oylik hisobot`).
3. The user sends files — one at a time or several at once. Files wait in a queue and the bot asks, one by one, what each should be called inside the ZIP:
   - the original extension (`.docx`, `.xlsx`, ...) is added automatically;
   - a slash puts the file in a folder: `Bayonnomalar/Noyabr bayoni`;
   - **📎 Asl nomini qoldirish** keeps the original name, **📎 Hammasiga asl nomini qoldirish** does it for the whole queue;
   - **🗑 Bu faylni qo'shmaslik** drops a file sent by mistake.
4. **📋 Ro'yxat** shows the contents; tapping a file lets the user rename or remove it.
5. **✅ ZIPni saqlash** builds the archive, stores it and sends it back.

**📂 Stored archives** — for each archive: download, view contents with sizes, add more files, rename, delete (with confirmation).

**🗂 Merge (yearly archive)** — tick several stored ZIPs (e.g. the 12 months of a year) and get one archive where each ZIP sits in its own folder:

```
2026 yillik hisobot.zip
├── 2026 Yanvar/Bayonnomalar/Yanvar bayoni.docx
├── 2026 Yanvar/Moliyaviy hisobot.xlsx
├── 2026 Fevral/...
└── ...
```

**Reliability**
- Unfinished sessions are saved to `DATA_DIR/sessions.json` and survive a bot restart.
- Updates from one user are processed one at a time, so files sent together as an album never overwrite each other.
- Duplicate names inside a ZIP get ` (2)`, ` (3)`...; characters Windows forbids are replaced; Uzbek apostrophes are kept.
- `ALLOWED_USERS` restricts the bot to specific Telegram accounts.

## Setup

### Recommended: Docker with a local Bot API server (files up to 2000 MB)

Monthly archives can exceed 100 MB. The public Telegram Bot API lets bots receive files only up to **20 MB** and send only up to **50 MB**. A self-hosted [Telegram Bot API server](https://github.com/tdlib/telegram-bot-api) raises both limits to **2000 MB**, and `docker-compose.yml` runs it next to the bot.

1. Get `api_id` and `api_hash` at https://my.telegram.org → *API development tools*.
2. Create the config and fill in `BOT_TOKEN`, `TELEGRAM_API_ID` and `TELEGRAM_API_HASH`:
   ```bash
   cp .env.example .env
   ```
3. If the bot ran on the public API before, log it out there once (a bot can be served by only one API server):
   ```bash
   curl https://api.telegram.org/bot<BOT_TOKEN>/logOut
   ```
4. Start everything:
   ```bash
   docker compose up -d --build
   ```

### Without a local server

```bash
pip install -r requirements.txt
cp .env.example .env   # fill in BOT_TOKEN
python -m bot
```

In this mode the 20 MB / 50 MB limits apply: files over 20 MB are rejected, and an archive larger than 50 MB is sent as several standalone ZIPs (`Name (1-qism).zip`, `Name (2-qism).zip`, ...). The stored archive itself always stays whole.

| Variable | Required | Description |
|---|---|---|
| `BOT_TOKEN` | yes | Bot token from @BotFather |
| `TELEGRAM_API_ID`, `TELEGRAM_API_HASH` | for Docker | Credentials for the local Bot API server |
| `TELEGRAM_API_URL` | no | Local Bot API server URL; set automatically by `docker-compose.yml` |
| `ALLOWED_USERS` | no | Comma-separated Telegram user IDs allowed to use the bot; empty means everyone |
| `DATA_DIR` | no | Storage folder for uploads and archives (default `data`) |

## Notes

- Archives are stored on disk in `DATA_DIR/archives/<user id>/`; back up the `data` folder to keep them.
- Archives are written with ZIP64, so sizes above 4 GB are not a problem for the format itself.

## Tests

```bash
pip install pytest
python -m pytest
```
