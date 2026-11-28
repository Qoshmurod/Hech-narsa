from pathlib import Path

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from ..config import MB, Limits
from .common import discard

router = Router(name="menu")

GREETING = (
    "Assalomu alaykum! 👋\n\n"
    "Men hujjatlaringizni (bayonnomalar, Excel hisobotlar va boshqalar) "
    "siz bergan nomlar bilan ZIP arxivga joylab, saqlab beraman.\n\n"
    "<b>Sizga qanday yordam kerak?</b>"
)


def help_text(limits: Limits) -> str:
    return (
        "<b>📦 Yangi ZIP yaratish</b>\n"
        "1. ZIP faylga nom bering\n"
        "2. Fayllarni yuboring — bittadan yoki bir nechtasini birga\n"
        "3. Har bir fayl uchun ZIP ichidagi nomini yozing\n"
        "4. «✅ ZIPni saqlash» ni bosing\n\n"
        "💡 Papkaga joylash: <code>Bayonnomalar/Noyabr bayoni</code>\n"
        "💡 Kengaytma (.xlsx, .docx) o'zi qo'shiladi\n"
        "💡 «📋 Ro'yxat» orqali faylni o'chirish yoki nomini o'zgartirish mumkin\n\n"
        "<b>📂 Mening ZIP arxivlarim</b>\n"
        "Saqlangan arxivni yuklab olish, tarkibini ko'rish, unga fayl qo'shish, "
        "nomini o'zgartirish yoki o'chirish.\n\n"
        "<b>🗂 Arxivlarni jamlash</b>\n"
        "Bir nechta oylik ZIPni bitta yillik arxivga yig'ish — har bir oy alohida papkada.\n\n"
        f"⚠️ Bitta fayl hajmi {limits.download // MB} MB dan oshmasin\n\n"
        "/start — bosh menyu"
    )


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start(message: Message, state: FSMContext, data_dir: Path) -> None:
    await discard(state, data_dir, message.from_user.id)
    await message.answer(GREETING, reply_markup=kb.main_menu())


@router.message(Command("help"))
async def cmd_help(message: Message, limits: Limits) -> None:
    await message.answer(help_text(limits))


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext, data_dir: Path) -> None:
    await discard(state, data_dir, message.from_user.id)
    await message.answer("❌ Bekor qilindi.\n\n<b>Sizga qanday yordam kerak?</b>", reply_markup=kb.main_menu())


@router.callback_query(F.data == "menu:home")
async def menu_home(cb: CallbackQuery) -> None:
    await cb.message.answer(GREETING, reply_markup=kb.main_menu())
    await cb.answer()


@router.callback_query(F.data == "menu:help")
async def menu_help(cb: CallbackQuery, limits: Limits) -> None:
    await cb.message.answer(help_text(limits), reply_markup=kb.main_menu())
    await cb.answer()
