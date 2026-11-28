import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass


MB = 1024 * 1024


@dataclass(frozen=True)
class Limits:
    download: int  # biggest file the bot can receive
    upload: int    # biggest file the bot can send


CLOUD_LIMITS = Limits(download=20 * MB, upload=50 * MB)
LOCAL_LIMITS = Limits(download=2000 * MB, upload=2000 * MB)


@dataclass(frozen=True)
class Config:
    token: str
    allowed_users: frozenset[int]
    data_dir: Path
    api_url: str | None  # local Bot API server, e.g. http://telegram-bot-api:8081

    @property
    def limits(self) -> Limits:
        return LOCAL_LIMITS if self.api_url else CLOUD_LIMITS


def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("BOT_TOKEN topilmadi. .env faylida BOT_TOKEN=... ni belgilang.")

    raw = os.getenv("ALLOWED_USERS", "").replace(" ", "")
    try:
        allowed = frozenset(int(x) for x in raw.split(",") if x)
    except ValueError:
        raise SystemExit("ALLOWED_USERS faqat vergul bilan ajratilgan raqamlardan iborat bo'lishi kerak.")

    data_dir = Path(os.getenv("DATA_DIR", "data")).resolve()
    api_url = os.getenv("TELEGRAM_API_URL", "").strip().rstrip("/") or None
    return Config(token=token, allowed_users=allowed, data_dir=data_dir, api_url=api_url)
