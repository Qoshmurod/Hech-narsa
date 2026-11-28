from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📦 Yangi ZIP yaratish", "menu:new")],
        [_btn("📂 Mening ZIP arxivlarim", "menu:archives")],
        [_btn("ℹ️ Yordam", "menu:help")],
    ])


def _collecting_rows() -> list[list[InlineKeyboardButton]]:
    return [
        [_btn("📋 Ro'yxat", "zip:list"), _btn("✅ ZIPni yaratish", "zip:done")],
        [_btn("❌ Bekor qilish", "zip:cancel")],
    ]


def collecting() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=_collecting_rows())


def keep_original() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [_btn("📎 Asl nomini qoldirish", "file:keep")],
        [_btn("🗑 Bu faylni qo'shmaslik", "file:skip")],
    ])


def items_list(names: list[str]) -> InlineKeyboardMarkup:
    rows = [[_btn(f"🗑 {i}. {n[:40]}", f"del:{i - 1}")] for i, n in enumerate(names, 1)]
    return InlineKeyboardMarkup(inline_keyboard=rows + _collecting_rows())


def archives(entries: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    rows = [[_btn(f"📦 {label[:50]}", f"arc:{key}")] for label, key in entries]
    rows.append([_btn("⬅️ Menyu", "menu:home")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
