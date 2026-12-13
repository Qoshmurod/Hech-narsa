"""Telegram handlers: text, files, /hisob and inline mode."""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    FSInputFile,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)

from bot import texts
from bot.files import SUPPORTED_EXTS, ConversionError, convert_file
from bot.translit import convert, text_stats

log = logging.getLogger(__name__)
router = Router()

TELEGRAM_LIMIT = 4096


def split_message(text: str, limit: int = TELEGRAM_LIMIT) -> list[str]:
    """Split text into Telegram-sized chunks, preferring line breaks, then spaces."""
    chunks = []
    while len(text) > limit:
        cut = text.rfind("\n", 0, limit)
        if cut <= 0:
            cut = text.rfind(" ", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(text[:cut])
        text = text[cut:].lstrip("\n ")
    if text:
        chunks.append(text)
    return chunks


@router.message(CommandStart())
@router.message(Command("help"))
async def cmd_start(message: Message, bot: Bot) -> None:
    me = await bot.me()
    await message.answer(texts.START.replace("{username}", me.username or "bot"))


@router.message(Command("hisob"))
async def cmd_hisob(message: Message, command: CommandObject) -> None:
    text = command.args
    if not text and message.reply_to_message:
        reply = message.reply_to_message
        text = reply.text or reply.caption
    if not text:
        await message.answer(texts.HISOB_USAGE)
        return
    await message.answer(texts.HISOB.format(**text_stats(text)))


@router.message(F.text & ~F.text.startswith("/"))
async def on_text(message: Message) -> None:
    result = convert(message.text)
    if result == message.text:
        await message.answer(texts.UNCHANGED)
        return
    for chunk in split_message(result):
        # Sent as plain text: the user's text must not be read as HTML.
        await message.answer(chunk, parse_mode=None)


@router.message(F.document)
async def on_document(message: Message, bot: Bot, max_file_mb: int) -> None:
    doc = message.document
    name = doc.file_name or "fayl"
    if Path(name).suffix.lower() not in SUPPORTED_EXTS:
        await message.answer(texts.UNSUPPORTED)
        return
    if doc.file_size and doc.file_size > max_file_mb * 1024 * 1024:
        await message.answer(texts.TOO_BIG.format(limit=max_file_mb))
        return

    status = await message.answer(texts.WORKING)
    workdir = Path(tempfile.mkdtemp(prefix="translit-"))
    try:
        # Keep the real extension; a fixed stem avoids odd characters in paths.
        src = workdir / f"input{Path(name).suffix.lower()}"
        await bot.download(doc, destination=src)
        result = await convert_file(src, name)
        await message.answer_document(FSInputFile(result, filename=result.name), caption=texts.DONE)
        await status.delete()
    except ConversionError as exc:
        log.warning("conversion failed for %s: %s", name, exc)
        await status.edit_text(texts.FAILED)
    except Exception:
        log.exception("unexpected error for %s", name)
        await status.edit_text(texts.FAILED)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@router.message()
async def on_other(message: Message) -> None:
    await message.answer(texts.NO_TEXT)


@router.inline_query()
async def on_inline(query: InlineQuery) -> None:
    text = query.query.strip()
    if not text:
        await query.answer([], cache_time=1, is_personal=True)
        return
    result = convert(text)
    await query.answer(
        [
            InlineQueryResultArticle(
                id="translit",
                title=texts.INLINE_TITLE,
                description=result[:200],
                input_message_content=InputTextMessageContent(message_text=result, parse_mode=None),
            )
        ],
        cache_time=60,
        is_personal=True,
    )
