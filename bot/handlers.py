"""Telegram handlers: text, files, the font button, /hisob and inline mode."""

from __future__ import annotations

import logging
import secrets
import shutil
import tempfile
from collections import OrderedDict
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (
    CallbackQuery,
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    Message,
)

from bot import texts
from bot.files import SUPPORTED_EXTS, ConversionError, convert_file
from bot.fonts import WORD_EXTS, set_font_file
from bot.translit import convert, text_stats

log = logging.getLogger(__name__)
router = Router()

TELEGRAM_LIMIT = 4096

FONT_CALLBACK = "font:"
# Converted Word files the font button can still be pressed for: token -> (file_id, file name).
# Kept in memory, newest last; after a restart the old buttons answer "expired".
_font_jobs: OrderedDict[str, tuple[str, str]] = OrderedDict()
FONT_JOBS_MAX = 5000


def remember_font_job(token: str, file_id: str, filename: str) -> None:
    _font_jobs[token] = (file_id, filename)
    while len(_font_jobs) > FONT_JOBS_MAX:
        _font_jobs.popitem(last=False)


def font_keyboard(token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=texts.FONT_BUTTON, callback_data=FONT_CALLBACK + token)]]
    )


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
        token = secrets.token_urlsafe(9) if result.suffix.lower() in WORD_EXTS else None
        sent = await message.answer_document(
            FSInputFile(result, filename=result.name),
            caption=texts.DONE,
            reply_markup=font_keyboard(token) if token else None,
        )
        if token and sent.document:
            remember_font_job(token, sent.document.file_id, result.name)
        await status.delete()
    except ConversionError as exc:
        log.warning("conversion failed for %s: %s", name, exc)
        await status.edit_text(texts.FAILED)
    except Exception:
        log.exception("unexpected error for %s", name)
        await status.edit_text(texts.FAILED)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


@router.callback_query(F.data.startswith(FONT_CALLBACK))
async def on_font_button(callback: CallbackQuery, bot: Bot) -> None:
    job = _font_jobs.pop(callback.data.removeprefix(FONT_CALLBACK), None)
    message = callback.message
    if job is None or not isinstance(message, Message):
        await callback.answer(texts.FONT_EXPIRED, show_alert=True)
        return
    file_id, name = job
    await callback.answer(texts.FONT_WORKING)
    await message.edit_reply_markup(reply_markup=None)  # one press is enough

    workdir = Path(tempfile.mkdtemp(prefix="font-"))
    try:
        src = workdir / f"input{Path(name).suffix.lower()}"
        await bot.download(file_id, destination=src)
        result = await set_font_file(src, name)
        await message.answer_document(FSInputFile(result, filename=name), caption=texts.FONT_DONE)
    except Exception:
        log.exception("font change failed for %s", name)
        await message.answer(texts.FAILED)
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
