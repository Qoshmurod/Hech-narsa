import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # python-dotenv is optional
    pass


@dataclass(frozen=True)
class Config:
    token: str
    allowed_users: frozenset[int]
    data_dir: Path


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
    return Config(token=token, allowed_users=allowed, data_dir=data_dir)
