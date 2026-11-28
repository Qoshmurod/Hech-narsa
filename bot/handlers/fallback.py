from aiogram import Router
from aiogram.types import CallbackQuery, Message

from .. import keyboards as kb
from .menu import GREETING

router = Router(name="fallback")


@router.callback_query()
async def stale_button(cb: CallbackQuery) -> None:
    await cb.answer("Bu tugma eskirgan. /start ni bosing.", show_alert=True)


@router.message()
async def no_session(message: Message) -> None:
    await message.answer(GREETING, reply_markup=kb.main_menu())
