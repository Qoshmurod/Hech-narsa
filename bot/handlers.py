import asyncio
import hashlib
import shutil
import uuid
import html
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from . import keyboards as kb
from .archiver import build_zip, split_items
from .config import MB, Limits
from .naming import inner_path, unique, zip_file_name
from .states import ZipFlow

def escape(text: str) -> str:
    return html.escape(text, quote=False)


SEND_TIMEOUT = 1800  # seconds; big archives take a while to upload

GREETING = (
    "Assalomu alaykum! 👋\n\n"
    "Men hujjatlaringizni (bayonnomalar, Excel hisobotlar va boshqalar) "
    "siz bergan nomlar bilan bitta ZIP arxivga joylab beraman.\n\n"
    "<b>Sizga qanday yordam kerak?</b>"
)

HELP = (
    "<b>Qanday ishlaydi:</b>\n"
    "1. «📦 Yangi ZIP yaratish» tugmasini bosing\n"
    "2. ZIP faylga nom bering\n"
    "3. Fayllarni bittadan yuboring (📎 fayl sifatida)\n"
    "4. Har bir fayldan so'ng uning ZIP ichidagi nomini yozing\n"
    "5. «✅ ZIPni yaratish» ni bosing\n\n"
    "💡 Papka ichiga joylash: <code>Bayonnomalar/Noyabr bayoni</code>\n"
    "💡 Kengaytma (.xlsx, .docx) o'zi qo'shiladi\n"
    "/start — bosh menyu"
)


def _tmp_dir(data_dir: Path, user_id: int) -> Path:
    return data_dir / "tmp" / str(user_id)


def _archive_dir(data_dir: Path, user_id: int) -> Path:
    return data_dir / "archives" / str(user_id)


def _key(name: str) -> str:
    return hashlib.sha1(name.encode()).hexdigest()[:16]


def _render(zip_name: str, names: list[str]) -> str:
    lines = [f"📦 <b>{escape(zip_name)}</b>"]
    if not names:
        lines.append("   <i>(hozircha bo'sh)</i>")
    for i, n in enumerate(names, 1):
        branch = "└" if i == len(names) else "├"
        lines.append(f"{branch} {i}. <code>{escape(n)}</code>")
    return "\n".join(lines)


async def _discard(state: FSMContext, data_dir: Path, user_id: int) -> None:
    await state.clear()
    shutil.rmtree(_tmp_dir(data_dir, user_id), ignore_errors=True)


async def _names(state: FSMContext) -> tuple[str, list[str]]:
    data = await state.get_data()
    return data.get("zip_name", ""), [i["name"] for i in data.get("items", [])]


router = Router()


# ---------- menu ----------

@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start(message: Message, state: FSMContext, data_dir: Path) -> None:
    await _discard(state, data_dir, message.from_user.id)
    await message.answer(GREETING, reply_markup=kb.main_menu())


def _help(limits: Limits) -> str:
    return HELP.replace("/start", f"⚠️ Bitta fayl hajmi {limits.download // MB} MB dan oshmasin\n\n/start", 1)


@router.message(Command("help"))
async def cmd_help(message: Message, limits: Limits) -> None:
    await message.answer(_help(limits))


@router.callback_query(F.data == "menu:home")
async def menu_home(cb: CallbackQuery) -> None:
    await cb.message.answer(GREETING, reply_markup=kb.main_menu())
    await cb.answer()


@router.callback_query(F.data == "menu:help")
async def menu_help(cb: CallbackQuery, limits: Limits) -> None:
    await cb.message.answer(_help(limits), reply_markup=kb.main_menu())
    await cb.answer()


@router.callback_query(F.data == "menu:new")
async def menu_new(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await _discard(state, data_dir, cb.from_user.id)
    await state.set_state(ZipFlow.zip_name)
    await cb.message.answer(
        "✏️ ZIP faylga nom bering.\n\nMasalan: <i>2026 Noyabr oylik hisobot</i>"
    )
    await cb.answer()


@router.callback_query(F.data == "menu:archives")
async def menu_archives(cb: CallbackQuery, data_dir: Path) -> None:
    folder = _archive_dir(data_dir, cb.from_user.id)
    zips = sorted(folder.glob("*.zip"), key=lambda p: p.stat().st_mtime, reverse=True) if folder.exists() else []
    if not zips:
        await cb.message.answer("📂 Hozircha arxivlar yo'q.", reply_markup=kb.main_menu())
    else:
        entries = [(p.name, _key(p.name)) for p in zips[:20]]
        await cb.message.answer(
            "📂 <b>Sizning ZIP arxivlaringiz</b>\nQaysi birini qayta yuboray?",
            reply_markup=kb.archives(entries),
        )
    await cb.answer()


@router.callback_query(F.data.startswith("arc:"))
async def send_archive(cb: CallbackQuery, bot: Bot, data_dir: Path) -> None:
    key = cb.data.removeprefix("arc:")
    folder = _archive_dir(data_dir, cb.from_user.id)
    match = next((p for p in folder.glob("*.zip") if _key(p.name) == key), None) if folder.exists() else None
    if match is None:
        await cb.answer("Arxiv topilmadi.", show_alert=True)
        return
    await cb.answer()
    await cb.message.answer("⏳ Yuborilmoqda...")
    await bot.send_document(
        cb.message.chat.id, FSInputFile(match, filename=match.name), request_timeout=SEND_TIMEOUT
    )


# ---------- ZIP name ----------

@router.message(ZipFlow.zip_name, F.text)
async def got_zip_name(message: Message, state: FSMContext) -> None:
    name = zip_file_name(message.text)
    if not name:
        await message.answer("❗ Nom bo'sh bo'lmasligi kerak. Qaytadan yozing:")
        return
    await state.update_data(zip_name=name, items=[])
    await state.set_state(ZipFlow.collecting)
    await message.answer(
        f"{_render(name, [])}\n\n"
        "📎 Endi ZIP ichiga joylanadigan fayllarni <b>bittadan</b> yuboring: "
        "bayonnomalar, Excel hisobotlar va boshqalar.\n"
        "Har bir fayldan so'ng uning nomini so'rayman.",
        reply_markup=kb.collecting(),
    )


@router.message(ZipFlow.zip_name)
async def zip_name_not_text(message: Message) -> None:
    await message.answer("✏️ Avval ZIP fayl nomini matn ko'rinishida yozing.")


# ---------- collecting files ----------

@router.message(ZipFlow.collecting, F.document)
async def got_document(message: Message, state: FSMContext, bot: Bot, data_dir: Path, limits: Limits) -> None:
    doc = message.document
    if doc.file_size and doc.file_size > limits.download:
        await message.answer(
            f"❗ Fayl {limits.download // MB} MB dan katta, bot uni qabul qila olmaydi.\n"
            "Katta fayllar uchun botni mahalliy Bot API server bilan ishga tushiring (README'ga qarang)."
        )
        return
    await message.answer("⏳ Yuklab olinmoqda...")
    folder = _tmp_dir(data_dir, message.from_user.id)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / uuid.uuid4().hex
    await bot.download(doc, destination=dest, timeout=SEND_TIMEOUT)

    original = doc.file_name or "fayl"
    ext = Path(original).suffix
    await state.update_data(pending={"path": str(dest), "original": original})
    await state.set_state(ZipFlow.file_name)
    ext_hint = f"• Kengaytma (<code>{escape(ext)}</code>) o'zi qo'shiladi\n" if ext else ""
    await message.answer(
        f"📄 Qabul qilindi: <code>{escape(original)}</code>\n\n"
        "✏️ <b>ZIP ichida bu fayl qanday nomlansin?</b>\n"
        f"{ext_hint}"
        "• Papkaga joylash: <code>Bayonnomalar/Noyabr bayoni</code>",
        reply_markup=kb.keep_original(),
    )


@router.message(ZipFlow.collecting, F.photo | F.video | F.audio | F.voice)
async def got_media(message: Message) -> None:
    await message.answer("❗ Iltimos, faylni 📎 <b>hujjat (File)</b> sifatida yuboring.")


@router.message(ZipFlow.collecting)
async def collecting_other(message: Message, state: FSMContext) -> None:
    zip_name, names = await _names(state)
    await message.answer(
        f"{_render(zip_name, names)}\n\n📎 Fayl yuboring yoki tugmalardan foydalaning.",
        reply_markup=kb.collecting(),
    )


# ---------- naming a file ----------

async def _add_pending(message: Message, state: FSMContext, text: str) -> None:
    data = await state.get_data()
    pending = data.get("pending")
    if not pending:
        await state.set_state(ZipFlow.collecting)
        return
    name = inner_path(text, pending["original"])
    if not name:
        await message.answer("❗ Nom noto'g'ri. Qaytadan yozing:")
        return
    items = data.get("items", [])
    name = unique(name, [i["name"] for i in items])
    items.append({"path": pending["path"], "name": name})
    await state.update_data(items=items, pending=None)
    await state.set_state(ZipFlow.collecting)
    await message.answer(
        f"✅ Qo'shildi: <code>{escape(name)}</code>\n\n"
        f"{_render(data['zip_name'], [i['name'] for i in items])}\n\n"
        "📎 Yana fayl yuboring yoki ZIPni yarating.",
        reply_markup=kb.collecting(),
    )


@router.message(ZipFlow.file_name, F.text)
async def got_file_name(message: Message, state: FSMContext) -> None:
    await _add_pending(message, state, message.text)


@router.callback_query(ZipFlow.file_name, F.data == "file:keep")
async def keep_name(cb: CallbackQuery, state: FSMContext) -> None:
    pending = (await state.get_data()).get("pending") or {}
    await cb.answer()
    await _add_pending(cb.message, state, pending.get("original", "fayl"))


@router.callback_query(ZipFlow.file_name, F.data == "file:skip")
async def skip_file(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    if pending := data.get("pending"):
        Path(pending["path"]).unlink(missing_ok=True)
    await state.update_data(pending=None)
    await state.set_state(ZipFlow.collecting)
    await cb.answer("Fayl qo'shilmadi")
    zip_name, names = await _names(state)
    await cb.message.answer(_render(zip_name, names), reply_markup=kb.collecting())


@router.message(ZipFlow.file_name)
async def file_name_other(message: Message) -> None:
    await message.answer("✏️ Avval oldingi faylga nom bering (matn yozing) yoki tugmani bosing.")


# ---------- list / delete / finish / cancel ----------

@router.callback_query(ZipFlow.collecting, F.data == "zip:list")
async def show_list(cb: CallbackQuery, state: FSMContext) -> None:
    zip_name, names = await _names(state)
    hint = "\n\nO'chirish uchun faylni bosing." if names else ""
    await cb.message.answer(_render(zip_name, names) + hint, reply_markup=kb.items_list(names))
    await cb.answer()


@router.callback_query(ZipFlow.collecting, F.data.startswith("del:"))
async def delete_item(cb: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    items = data.get("items", [])
    idx = int(cb.data.removeprefix("del:"))
    if not 0 <= idx < len(items):
        await cb.answer("Bu fayl allaqachon o'chirilgan.", show_alert=True)
        return
    removed = items.pop(idx)
    Path(removed["path"]).unlink(missing_ok=True)
    await state.update_data(items=items)
    names = [i["name"] for i in items]
    await cb.answer(f"O'chirildi: {removed['name'][:150]}")
    await cb.message.edit_text(_render(data["zip_name"], names), reply_markup=kb.items_list(names))


@router.callback_query(ZipFlow.collecting, F.data == "zip:done")
async def finish(cb: CallbackQuery, state: FSMContext, bot: Bot, data_dir: Path, limits: Limits) -> None:
    data = await state.get_data()
    items = [(Path(i["path"]), i["name"]) for i in data.get("items", [])]
    if not items:
        await cb.answer("Hali birorta fayl qo'shilmadi.", show_alert=True)
        return
    await cb.answer()
    await cb.message.answer("⏳ ZIP tayyorlanmoqda...")

    out_dir = _archive_dir(data_dir, cb.from_user.id)
    existing = [p.name for p in out_dir.glob("*.zip")] if out_dir.exists() else []
    base = unique(data["zip_name"], existing)

    total = sum(src.stat().st_size for src, _ in items)
    budget = limits.upload - 2 * MB  # room for ZIP headers
    groups = [items] if total <= budget else split_items(items, budget)
    if len(groups) == 1:
        targets = [(out_dir / base, items)]
    else:
        stem = base.removesuffix(".zip")
        targets = [(out_dir / f"{stem} ({n}-qism).zip", g) for n, g in enumerate(groups, 1)]
        await cb.message.answer(
            f"ℹ️ Fayllar jami {total / MB:.0f} MB. Telegram bot {limits.upload // MB} MB dan katta faylni "
            f"yubora olmaydi, shuning uchun ZIP {len(groups)} qismga bo'lindi.\n"
            "Bitta butun ZIP uchun botni mahalliy Bot API server bilan ishga tushiring (README'ga qarang)."
        )

    for target, group in targets:
        await asyncio.to_thread(build_zip, target, group)
    await _discard(state, data_dir, cb.from_user.id)

    for target, group in targets:
        caption = f"✅ Tayyor!\n\n{_render(target.name, [n for _, n in group])}"
        if target.stat().st_size > limits.upload:
            await cb.message.answer(caption + f"\n\n⚠️ Bu qism {limits.upload // MB} MB dan katta, yuborib bo'lmadi.")
            continue
        await bot.send_document(
            cb.message.chat.id,
            FSInputFile(target, filename=target.name),
            caption=caption[:1024],
            request_timeout=SEND_TIMEOUT,
        )
    await cb.message.answer("Yana nima yordam kerak?", reply_markup=kb.main_menu())


@router.callback_query(F.data == "zip:cancel")
async def cancel(cb: CallbackQuery, state: FSMContext, data_dir: Path) -> None:
    await _discard(state, data_dir, cb.from_user.id)
    await cb.answer("Bekor qilindi")
    await cb.message.answer("❌ Bekor qilindi.\n\n<b>Sizga qanday yordam kerak?</b>", reply_markup=kb.main_menu())


# ---------- fallbacks ----------

@router.callback_query()
async def stale_button(cb: CallbackQuery) -> None:
    await cb.answer("Bu tugma eskirgan. /start ni bosing.", show_alert=True)


@router.message()
async def no_session(message: Message) -> None:
    await message.answer(GREETING, reply_markup=kb.main_menu())
