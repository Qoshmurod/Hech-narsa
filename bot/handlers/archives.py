"""Stored archives: open, download, list contents, add files, rename, delete, merge."""

import asyncio
import datetime
from pathlib import Path, PurePosixPath

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from ..archiver import entries, merge_zips
from ..config import Limits
from ..naming import unique, zip_file_name
from ..states import ArchiveFlow
from .common import (
    archive_dir, discard, escape, find_archive, human_size, key, list_archives, send_zip,
)
from .create import start_collecting

router = Router(name="archives")
MAX_LISTED = 30


def _card(path: Path) -> str:
    st = path.stat()
    changed = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%d.%m.%Y %H:%M")
    return (
        f"📦 <b>{escape(path.name)}</b>\n\n"
        f"📄 Fayllar: {len(entries(path))} ta\n"
        f"💾 Hajmi: {human_size(st.st_size)}\n"
        f"🕓 O'zgartirilgan: {changed}"
    )


async def _resolve(cb: CallbackQuery, data_dir: Path, prefix: str) -> Path | None:
    path = find_archive(data_dir, cb.from_user.id, cb.data.removeprefix(prefix))
    if path is None:
        await cb.answer("Arxiv topilmadi — u o'chirilgan yoki nomi o'zgargan bo'lishi mumkin.", show_alert=True)
    return path


async def _show_list(message: Message, data_dir: Path, user_id: int) -> None:
    zips = list_archives(data_dir, user_id)
    if not zips:
        await message.answer("📂 Hozircha saqlangan arxivlar yo'q.", reply_markup=kb.main_menu())
        return
    more = f"\n<i>(eng yangi {MAX_LISTED} tasi ko'rsatildi)</i>" if len(zips) > MAX_LISTED else ""
    await message.answer(
        f"📂 <b>Sizning ZIP arxivlaringiz</b> — {len(zips)} ta{more}\nQaysi biri bilan ishlaymiz?",
        reply_markup=kb.archives([(p.name, key(p.name)) for p in zips[:MAX_LISTED]]),
    )


# ---------- list & card ----------

@router.callback_query(F.data == "menu:archives")
async def menu_archives(cb: CallbackQuery, data_dir: Path) -> None:
    await cb.answer()
    await _show_list(cb.message, data_dir, cb.from_user.id)


@router.callback_query(F.data.startswith("arc:"))
async def open_card(cb: CallbackQuery, data_dir: Path) -> None:
    if path := await _resolve(cb, data_dir, "arc:"):
        await cb.answer()
        await cb.message.answer(_card(path), reply_markup=kb.archive_card(key(path.name)))


@router.callback_query(F.data.startswith("arcdl:"))
async def download(cb: CallbackQuery, bot: Bot, data_dir: Path, limits: Limits) -> None:
    if path := await _resolve(cb, data_dir, "arcdl:"):
        await cb.answer("Yuborilmoqda...")
        await send_zip(bot, cb.message.chat.id, path, limits, data_dir)


@router.callback_query(F.data.startswith("arcls:"))
async def contents(cb: CallbackQuery, data_dir: Path) -> None:
    path = await _resolve(cb, data_dir, "arcls:")
    if not path:
        return
    await cb.answer()
    lines = [f"📄 <code>{escape(i.filename)}</code> — {human_size(i.file_size)}" for i in entries(path)]
    header = f"📦 <b>{escape(path.name)}</b> tarkibi ({len(lines)} ta fayl):\n\n"
    chunk = header
    for line in lines or ["<i>(bo'sh)</i>"]:
        if len(chunk) + len(line) > 3800:
            await cb.message.answer(chunk)
            chunk = ""
        chunk += line + "\n"
    await cb.message.answer(chunk, reply_markup=kb.archive_card(key(path.name)))


# ---------- add files ----------

@router.callback_query(F.data.startswith("arcadd:"))
async def add_files(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    path = await _resolve(cb, data_dir, "arcadd:")
    if not path:
        return
    await cb.answer()
    await discard(state, data_dir, cb.from_user.id)
    await start_collecting(
        cb.message, state, path.name, target=path.name, existing=[i.filename for i in entries(path)],
    )


# ---------- rename ----------

@router.callback_query(F.data.startswith("arcren:"))
async def rename_start(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    path = await _resolve(cb, data_dir, "arcren:")
    if not path:
        return
    await cb.answer()
    await discard(state, data_dir, cb.from_user.id)
    await state.set_state(ArchiveFlow.rename)
    await state.update_data(rename_target=path.name)
    await cb.message.answer(f"✏️ <b>{escape(path.name)}</b> uchun yangi nom yozing:")


@router.message(ArchiveFlow.rename, F.text)
async def rename_done(message: Message, state: FSMContext, data_dir: Path) -> None:
    old_name = (await state.get_data()).get("rename_target", "")
    folder = archive_dir(data_dir, message.from_user.id)
    old = folder / old_name
    new_name = zip_file_name(message.text)
    if not new_name:
        await message.answer("❗ Nom bo'sh bo'lmasligi kerak. Qaytadan yozing:")
        return
    await state.clear()
    if not old.exists():
        await message.answer("❗ Arxiv topilmadi.", reply_markup=kb.main_menu())
        return
    if new_name != old_name:
        new_name = unique(new_name, [p.name for p in list_archives(data_dir, message.from_user.id) if p != old])
        old = old.rename(folder / new_name)
    await message.answer(f"✅ Nomi o'zgartirildi.\n\n{_card(old)}", reply_markup=kb.archive_card(key(old.name)))


@router.message(ArchiveFlow.rename)
async def rename_other(message: Message) -> None:
    await message.answer("✏️ Yangi nomni matn ko'rinishida yozing.")


# ---------- delete ----------

@router.callback_query(F.data.startswith("arcdel:"))
async def delete_ask(cb: CallbackQuery, data_dir: Path) -> None:
    if path := await _resolve(cb, data_dir, "arcdel:"):
        await cb.answer()
        await cb.message.answer(
            f"🗑 <b>{escape(path.name)}</b> butunlay o'chirilsinmi? Buni qaytarib bo'lmaydi.",
            reply_markup=kb.confirm_delete(key(path.name)),
        )


@router.callback_query(F.data.startswith("arcdelok:"))
async def delete_do(cb: CallbackQuery, data_dir: Path) -> None:
    if path := await _resolve(cb, data_dir, "arcdelok:"):
        path.unlink(missing_ok=True)
        await cb.answer("O'chirildi")
        await cb.message.edit_text(f"🗑 <b>{escape(path.name)}</b> o'chirildi.")
        await _show_list(cb.message, data_dir, cb.from_user.id)


# ---------- merge (yearly archive) ----------

def _merge_entries(data_dir: Path, user_id: int) -> list[tuple[str, str]]:
    zips = sorted(list_archives(data_dir, user_id), key=lambda p: p.name.lower())
    return [(p.name, key(p.name)) for p in zips[:MAX_LISTED]]


@router.callback_query(F.data == "merge:start")
async def merge_start(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await cb.answer()
    await discard(state, data_dir, cb.from_user.id)
    options = _merge_entries(data_dir, cb.from_user.id)
    if len(options) < 2:
        await cb.message.answer(
            "🗂 Jamlash uchun kamida 2 ta saqlangan arxiv kerak.", reply_markup=kb.main_menu(),
        )
        return
    await state.set_state(ArchiveFlow.merge_select)
    await state.update_data(selected=[])
    await cb.message.answer(
        "🗂 <b>Arxivlarni jamlash</b>\n\nBitta arxivga yig'iladigan ZIPlarni belgilang "
        "(masalan, yilning 12 oyi). Har biri yangi arxiv ichida o'z nomidagi papkaga joylanadi.",
        reply_markup=kb.merge_select(options, set()),
    )


@router.callback_query(ArchiveFlow.merge_select, F.data.startswith("msel:"))
async def merge_toggle(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    k = cb.data.removeprefix("msel:")
    selected = (await state.get_data()).get("selected", [])
    selected.remove(k) if k in selected else selected.append(k)
    await state.update_data(selected=selected)
    await cb.answer()
    await cb.message.edit_reply_markup(
        reply_markup=kb.merge_select(_merge_entries(data_dir, cb.from_user.id), set(selected)),
    )


@router.callback_query(ArchiveFlow.merge_select, F.data == "merge:next")
async def merge_next(cb: CallbackQuery, state: FSMContext) -> None:
    selected = (await state.get_data()).get("selected", [])
    if len(selected) < 2:
        await cb.answer("Kamida 2 ta arxivni belgilang.", show_alert=True)
        return
    await cb.answer()
    await state.set_state(ArchiveFlow.merge_name)
    await cb.message.answer(
        f"✏️ {len(selected)} ta arxiv jamlanadi. Yangi arxivga nom bering.\n\n"
        f"Masalan: <i>{datetime.date.today().year} yillik hisobot</i>"
    )


@router.callback_query(F.data == "merge:cancel")
async def merge_cancel(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await discard(state, data_dir, cb.from_user.id)
    await cb.answer("Bekor qilindi")
    await cb.message.answer("❌ Bekor qilindi.\n\n<b>Sizga qanday yordam kerak?</b>", reply_markup=kb.main_menu())


@router.message(ArchiveFlow.merge_name, F.text)
async def merge_done(message: Message, state: FSMContext, bot: Bot, data_dir: Path, limits: Limits) -> None:
    name = zip_file_name(message.text)
    if not name:
        await message.answer("❗ Nom bo'sh bo'lmasligi kerak. Qaytadan yozing:")
        return
    uid = message.from_user.id
    selected = set((await state.get_data()).get("selected", []))
    await state.clear()
    sources = sorted((p for p in list_archives(data_dir, uid) if key(p.name) in selected), key=lambda p: p.name.lower())
    if len(sources) < 2:
        await message.answer("❗ Belgilangan arxivlar topilmadi.", reply_markup=kb.main_menu())
        return

    await message.answer("⏳ Jamlanmoqda...")
    folders: list[str] = []
    pairs = []
    for src in sources:
        folder = unique(PurePosixPath(src.name).stem, folders)
        folders.append(folder)
        pairs.append((src, folder))
    target = archive_dir(data_dir, uid) / unique(name, [p.name for p in list_archives(data_dir, uid)])
    await asyncio.to_thread(merge_zips, target, pairs)

    tree = "\n".join(f"├ 📁 {escape(f)}/" for f in folders)
    await message.answer(
        f"✅ Jamlandi!\n\n📦 <b>{escape(target.name)}</b>\n{tree}\n\n"
        f"📊 Jami: {len(entries(target))} ta fayl, {human_size(target.stat().st_size)}"
    )
    await send_zip(bot, message.chat.id, target, limits, data_dir)
    await message.answer("Yana nima yordam kerak?", reply_markup=kb.main_menu())


@router.message(ArchiveFlow.merge_name)
async def merge_name_other(message: Message) -> None:
    await message.answer("✏️ Arxiv nomini matn ko'rinishida yozing.")


@router.message(ArchiveFlow.merge_select)
async def merge_select_other(message: Message) -> None:
    await message.answer("☝️ Yuqoridagi ro'yxatdan arxivlarni belgilang va «Davom etish» ni bosing.")
