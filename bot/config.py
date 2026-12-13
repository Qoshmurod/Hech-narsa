"""Settings from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    bot_token: str
    # Telegram's cloud Bot API lets bots download files up to 20 MB.
    max_file_mb: int = 20
    log_level: str = "INFO"


def load_config() -> Config:
    token = os.environ.get("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("BOT_TOKEN is not set")
    return Config(
        bot_token=token,
        max_file_mb=int(os.environ.get("MAX_FILE_MB", "20")),
        log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
    )
