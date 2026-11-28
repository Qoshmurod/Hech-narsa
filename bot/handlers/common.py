import asyncio
import hashlib
import html
import shutil
import uuid
from pathlib import Path

from aiogram import Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import FSInputFile

from ..archiver import split_zip
from ..config import MB, Limits

SEND_TIMEOUT = 1800  # seconds; big archives take a while to upload
SHOW_ITEMS = 40      # longest list printed in one message


def escape(text: str) -> str:
    return html.escape(text, quote=False)


def human_size(n: int) -> str:
    if n >= MB:
        return f"{n / MB:.1f} MB"
    return f"{max(n, 1) / 1024:.0f} KB"


def tmp_dir(data_dir: Path, user_id: int) -> Path:
    return data_dir / "tmp" / str(user_id)


def archive_dir(data_dir: Path, user_id: int) -> Path:
    return data_dir / "archives" / str(user_id)


def key(name: str) -> str:
    return hashlib.sha1(name.encode()).hexdigest()[:16]


def list_archives(data_dir: Path, user_id: int) -> list[Path]:
    folder = archive_dir(data_dir, user_id)
    if not folder.exists():
        return []
    return sorted(folder.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)


def find_archive(data_dir: Path, user_id: int, k: str) -> Path | None:
    return next((p for p in list_archives(data_dir, user_id) if key(p.name) == k), None)


def render(zip_name: str, names: list[str], existing: int = 0) -> str:
    lines = [f"📦 <b>{escape(zip_name)}</b>"]
    if existing:
        lines.append(f"   📁 avvaldan bor: {existing} ta fayl")
    if not names:
        lines.append("   <i>(yangi fayl hali yo'q)</i>" if existing else "   <i>(hozircha bo'sh)</i>")
    shown = names[:SHOW_ITEMS]
    for i, n in enumerate(shown, 1):
        branch = "└" if i == len(shown) and len(names) <= SHOW_ITEMS else "├"
        lines.append(f"{branch} {i}. <code>{escape(n)}</code>")
    if len(names) > SHOW_ITEMS:
        lines.append(f"└ ... yana {len(names) - SHOW_ITEMS} ta")
    return "\n".join(lines)


async def discard(state: FSMContext, data_dir: Path, user_id: int) -> None:
    await state.clear()
    shutil.rmtree(tmp_dir(data_dir, user_id), ignore_errors=True)


async def send_zip(bot: Bot, chat_id: int, path: Path, limits: Limits, data_dir: Path, caption: str = "") -> None:
    """Send a ZIP; if Telegram would refuse it as too big, send it as several standalone parts.

    The stored archive itself always stays whole.
    """
    size = path.stat().st_size
    if size <= limits.upload:
        await bot.send_document(
            chat_id, FSInputFile(path, filename=path.name), caption=caption[:1024] or None,
            request_timeout=SEND_TIMEOUT,
        )
        return

    work = data_dir / "tmp" / f"send-{uuid.uuid4().hex}"
    try:
        budget = max(limits.upload - 2 * MB, limits.upload * 9 // 10)  # room for ZIP headers
        parts = await asyncio.to_thread(split_zip, path, work, budget)
        await bot.send_message(
            chat_id,
            f"ℹ️ <b>{escape(path.name)}</b> hajmi {human_size(size)}. Telegram bot {limits.upload // MB} MB "
            f"dan katta faylni yubora olmaydi, shuning uchun {len(parts)} qismga bo'lib yuboraman. "
            "Arxivning o'zi butunligicha saqlangan.\n"
            "Bitta butun fayl olish uchun botni mahalliy Bot API server bilan ishga tushiring (README).",
        )
        if caption:
            await bot.send_message(chat_id, caption)
        for n, part in enumerate(parts, 1):
            if part.stat().st_size > limits.upload:
                await bot.send_message(chat_id, f"⚠️ {n}-qism juda katta ({human_size(part.stat().st_size)}), yuborib bo'lmadi.")
                continue
            await bot.send_document(
                chat_id, FSInputFile(part, filename=part.name), caption=f"{n}/{len(parts)}",
                request_timeout=SEND_TIMEOUT,
            )
    finally:
        shutil.rmtree(work, ignore_errors=True)
