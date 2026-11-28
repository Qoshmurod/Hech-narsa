"""Building a ZIP: naming it, receiving files, naming each file, saving."""

import asyncio
import uuid
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from ..archiver import append_zip, build_zip, entries
from ..config import MB, Limits
from ..naming import inner_path, unique, zip_file_name
from ..states import ZipFlow
from .common import (
    archive_dir, discard, escape, human_size, list_archives, render, send_zip, tmp_dir,
)

router = Router(name="create")


# ---------- helpers ----------

def _summary(data: dict) -> str:
    names = [i["name"] for i in data.get("items", [])]
    return render(data.get("zip_name", ""), names, len(data.get("existing", [])))


def _taken(data: dict, skip: int | None = None) -> list[str]:
    names = [i["name"] for n, i in enumerate(data.get("items", [])) if n != skip]
    return data.get("existing", []) + names


async def start_collecting(
    message: Message, state: FSMContext, zip_name: str,
    target: str | None = None, existing: list[str] | None = None,
) -> None:
    """Open a session. With target set, files are appended to that stored archive."""
    await state.set_state(ZipFlow.collecting)
    await state.set_data({"zip_name": zip_name, "target": target, "existing": existing or [], "items": [], "queue": []})
    await message.answer(
        f"{_summary(await state.get_data())}\n\n"
        "📎 Endi ZIP ichiga joylanadigan fayllarni yuboring: bayonnomalar, Excel hisobotlar va boshqalar.\n"
        "Bittadan ham, bir nechtasini birga ham yuborish mumkin — har biri uchun nomini so'rayman.",
        reply_markup=kb.collecting(),
    )


async def _ask_name(message: Message, queue: list[dict], prefix: str = "") -> None:
    cur = queue[0]
    ext = Path(cur["original"]).suffix
    ext_hint = f"• Kengaytma (<code>{escape(ext)}</code>) o'zi qo'shiladi\n" if ext else ""
    waiting = f"\n\n📥 Navbatda yana {len(queue) - 1} ta fayl" if len(queue) > 1 else ""
    await message.answer(
        f"{prefix}📄 <code>{escape(cur['original'])}</code>\n\n"
        "✏️ <b>ZIP ichida bu fayl qanday nomlansin?</b>\n"
        f"{ext_hint}"
        f"• Papkaga joylash: <code>Bayonnomalar/Noyabr bayoni</code>{waiting}",
        reply_markup=kb.name_file(len(queue)),
    )


async def _continue(message: Message, state: FSMContext, prefix: str = "") -> None:
    """After a file was named or skipped: ask about the next one, or show the list."""
    data = await state.get_data()
    if data.get("queue"):
        await state.set_state(ZipFlow.file_name)
        await _ask_name(message, data["queue"], prefix)
    else:
        await state.set_state(ZipFlow.collecting)
        await message.answer(
            f"{prefix}{_summary(data)}\n\n📎 Yana fayl yuboring yoki ZIPni saqlang.",
            reply_markup=kb.collecting(),
        )


def _name_first(data: dict, text: str) -> str | None:
    """Move the first queued file into the item list under the given name."""
    cur = data["queue"][0]
    name = inner_path(text, cur["original"])
    if not name:
        return None
    name = unique(name, _taken(data))
    data["items"].append({"path": cur["path"], "name": name})
    data["queue"].pop(0)
    return name


# ---------- ZIP name ----------

@router.callback_query(F.data == "menu:new")
async def menu_new(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await discard(state, data_dir, cb.from_user.id)
    await state.set_state(ZipFlow.zip_name)
    await cb.message.answer("✏️ ZIP faylga nom bering.\n\nMasalan: <i>2026 Noyabr oylik hisobot</i>")
    await cb.answer()


@router.message(ZipFlow.zip_name, F.text)
async def got_zip_name(message: Message, state: FSMContext) -> None:
    name = zip_file_name(message.text)
    if not name:
        await message.answer("❗ Nom bo'sh bo'lmasligi kerak. Qaytadan yozing:")
        return
    await start_collecting(message, state, name)


@router.message(ZipFlow.zip_name)
async def zip_name_not_text(message: Message) -> None:
    await message.answer("✏️ Avval ZIP fayl nomini matn ko'rinishida yozing.")


# ---------- receiving files ----------

@router.message(StateFilter(ZipFlow.collecting, ZipFlow.file_name), F.document)
async def got_document(message: Message, state: FSMContext, bot: Bot, data_dir: Path, limits: Limits) -> None:
    doc = message.document
    original = doc.file_name or "fayl"
    if doc.file_size and doc.file_size > limits.download:
        await message.answer(
            f"❗ <code>{escape(original)}</code> hajmi {human_size(doc.file_size)} — "
            f"{limits.download // MB} MB dan katta, bot uni qabul qila olmaydi.\n"
            "Katta fayllar uchun botni mahalliy Bot API server bilan ishga tushiring (README'ga qarang)."
        )
        return
    if doc.file_size and doc.file_size > 20 * MB:
        await message.answer(f"⏳ <code>{escape(original)}</code> yuklab olinmoqda ({human_size(doc.file_size)})...")

    folder = tmp_dir(data_dir, message.from_user.id)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / uuid.uuid4().hex
    await bot.download(doc, destination=dest, timeout=1800)

    data = await state.get_data()
    queue = data.get("queue", [])
    queue.append({"path": str(dest), "original": original})
    await state.update_data(queue=queue)
    if len(queue) == 1:
        await state.set_state(ZipFlow.file_name)
        await _ask_name(message, queue)
    else:
        await message.answer(
            f"📥 Navbatga qo'shildi: <code>{escape(original)}</code> (nom kutayotganlar: {len(queue)} ta)",
            reply_markup=kb.keep_all(len(queue)),
        )


@router.message(StateFilter(ZipFlow.collecting, ZipFlow.file_name), F.photo | F.video | F.audio | F.voice)
async def got_media(message: Message) -> None:
    await message.answer("❗ Iltimos, faylni 📎 <b>hujjat (File)</b> sifatida yuboring — aks holda Telegram uni siqib, nomini o'chirib yuboradi.")


# ---------- naming queued files ----------

@router.message(ZipFlow.file_name, F.text)
async def got_file_name(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    if not data.get("queue"):
        await _continue(message, state)
        return
    name = _name_first(data, message.text)
    if not name:
        await message.answer("❗ Nom noto'g'ri. Qaytadan yozing:")
        return
    await state.set_data(data)
    await _continue(message, state, f"✅ Qo'shildi: <code>{escape(name)}</code>\n\n")


@router.callback_query(ZipFlow.file_name, F.data == "file:keep")
async def keep_name(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    data = await state.get_data()
    if not data.get("queue"):
        await _continue(cb.message, state)
        return
    name = _name_first(data, data["queue"][0]["original"])
    await state.set_data(data)
    await _continue(cb.message, state, f"✅ Qo'shildi: <code>{escape(name or '')}</code>\n\n")


@router.callback_query(ZipFlow.file_name, F.data == "file:keepall")
async def keep_all(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer()
    data = await state.get_data()
    added = 0
    while data.get("queue"):
        _name_first(data, data["queue"][0]["original"])
        added += 1
    await state.set_data(data)
    await _continue(cb.message, state, f"✅ {added} ta fayl asl nomi bilan qo'shildi.\n\n")


@router.callback_query(ZipFlow.file_name, F.data == "file:skip")
async def skip_file(cb: CallbackQuery, state: FSMContext) -> None:
    await cb.answer("Fayl qo'shilmadi")
    data = await state.get_data()
    if data.get("queue"):
        Path(data["queue"].pop(0)["path"]).unlink(missing_ok=True)
        await state.set_data(data)
    await _continue(cb.message, state, "🗑 Fayl qo'shilmadi.\n\n")


@router.message(ZipFlow.file_name)
async def file_name_other(message: Message) -> None:
    await message.answer("✏️ Avval faylga nom bering (matn yozing) yoki tugmalardan birini bosing.")


# ---------- list, rename, delete ----------

@router.callback_query(StateFilter(ZipFlow.collecting, ZipFlow.rename_item), F.data == "zip:list")
async def show_list(cb: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ZipFlow.collecting)
    data = await state.get_data()
    names = [i["name"] for i in data.get("items", [])]
    hint = "\n\nO'chirish yoki nomini o'zgartirish uchun faylni bosing." if names else ""
    await cb.message.answer(_summary(data) + hint, reply_markup=kb.items_list(names))
    await cb.answer()


@router.callback_query(ZipFlow.collecting, F.data.startswith("item:"))
async def item_menu(cb: CallbackQuery, state: FSMContext) -> None:
    items = (await state.get_data()).get("items", [])
    idx = int(cb.data.removeprefix("item:"))
    if not 0 <= idx < len(items):
        await cb.answer("Bu fayl endi ro'yxatda yo'q.", show_alert=True)
        return
    await cb.answer()
    await cb.message.answer(f"📄 <code>{escape(items[idx]['name'])}</code>", reply_markup=kb.item_actions(idx))


@router.callback_query(ZipFlow.collecting, F.data.startswith("idel:"))
async def delete_item(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    idx = int(cb.data.removeprefix("idel:"))
    if not 0 <= idx < len(data.get("items", [])):
        await cb.answer("Bu fayl allaqachon o'chirilgan.", show_alert=True)
        return
    removed = data["items"].pop(idx)
    Path(removed["path"]).unlink(missing_ok=True)
    await state.set_data(data)
    await cb.answer("O'chirildi")
    names = [i["name"] for i in data["items"]]
    await cb.message.edit_text(
        f"🗑 O'chirildi: <code>{escape(removed['name'])}</code>\n\n{_summary(data)}",
        reply_markup=kb.items_list(names),
    )


@router.callback_query(ZipFlow.collecting, F.data.startswith("iren:"))
async def rename_item_start(cb: CallbackQuery, state: FSMContext) -> None:
    items = (await state.get_data()).get("items", [])
    idx = int(cb.data.removeprefix("iren:"))
    if not 0 <= idx < len(items):
        await cb.answer("Bu fayl endi ro'yxatda yo'q.", show_alert=True)
        return
    await state.update_data(rename_idx=idx)
    await state.set_state(ZipFlow.rename_item)
    await cb.answer()
    await cb.message.answer(
        f"✏️ <code>{escape(items[idx]['name'])}</code> uchun yangi nom yozing:",
        reply_markup=kb.back_to_list(),
    )


@router.message(ZipFlow.rename_item, F.text)
async def rename_item_done(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    idx = data.get("rename_idx", -1)
    items = data.get("items", [])
    if not 0 <= idx < len(items):
        await _continue(message, state)
        return
    old = items[idx]["name"]
    name = inner_path(message.text, old)
    if not name:
        await message.answer("❗ Nom noto'g'ri. Qaytadan yozing:")
        return
    items[idx]["name"] = unique(name, _taken(data, skip=idx))
    await state.set_data(data)
    await state.set_state(ZipFlow.collecting)
    await message.answer(
        f"✏️ <code>{escape(old)}</code> → <code>{escape(items[idx]['name'])}</code>\n\n{_summary(data)}",
        reply_markup=kb.items_list([i["name"] for i in items]),
    )


@router.message(ZipFlow.rename_item)
async def rename_item_other(message: Message) -> None:
    await message.answer("✏️ Yangi nomni matn ko'rinishida yozing.")


# ---------- save / cancel ----------

@router.callback_query(ZipFlow.collecting, F.data == "zip:done")
async def finish(cb: CallbackQuery, state: FSMContext, bot: Bot, data_dir: Path, limits: Limits) -> None:
    data = await state.get_data()
    items = data.get("items", [])
    if not items:
        await cb.answer("Hali birorta fayl qo'shilmadi.", show_alert=True)
        return
    await cb.answer()
    await cb.message.answer("⏳ Saqlanmoqda...")

    out_dir = archive_dir(data_dir, cb.from_user.id)
    pairs = [(Path(i["path"]), i["name"]) for i in items]
    if data.get("target"):
        target = out_dir / data["target"]
        if not target.exists():
            await discard(state, data_dir, cb.from_user.id)
            await cb.message.answer("❗ Arxiv topilmadi — u o'chirilgan bo'lishi mumkin.", reply_markup=kb.main_menu())
            return
        await asyncio.to_thread(append_zip, target, pairs)
        title = f"✅ Arxivga {len(items)} ta fayl qo'shildi!"
    else:
        target = out_dir / unique(data["zip_name"], [p.name for p in list_archives(data_dir, cb.from_user.id)])
        await asyncio.to_thread(build_zip, target, pairs)
        title = "✅ ZIP saqlandi!"
    await discard(state, data_dir, cb.from_user.id)

    total = len(entries(target))
    await cb.message.answer(
        f"{title}\n\n{render(target.name, [i['name'] for i in items], len(data.get('existing', [])))}\n\n"
        f"📊 Jami: {total} ta fayl, {human_size(target.stat().st_size)}"
    )
    await send_zip(bot, cb.message.chat.id, target, limits, data_dir)
    await cb.message.answer("Yana nima yordam kerak?", reply_markup=kb.main_menu())


@router.callback_query(F.data == "zip:cancel")
async def cancel(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await discard(state, data_dir, cb.from_user.id)
    await cb.answer("Bekor qilindi")
    await cb.message.answer("❌ Bekor qilindi.\n\n<b>Sizga qanday yordam kerak?</b>", reply_markup=kb.main_menu())


@router.message(ZipFlow.collecting)
async def collecting_other(message: Message, state: FSMContext) -> None:
    await message.answer(
        f"{_summary(await state.get_data())}\n\n📎 Fayl yuboring yoki tugmalardan foydalaning.",
        reply_markup=kb.collecting(),
    )
