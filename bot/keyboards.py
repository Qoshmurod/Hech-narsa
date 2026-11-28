from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def _btn(text: str, data: str) -> InlineKeyboardButton:
    return InlineKeyboardButton(text=text, callback_data=data)


def _kb(rows: list[list[InlineKeyboardButton]]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=rows)


def main_menu() -> InlineKeyboardMarkup:
    return _kb([
        [_btn("📦 Yangi ZIP yaratish", "menu:new")],
        [_btn("📂 Mening ZIP arxivlarim", "menu:archives")],
        [_btn("🗂 Arxivlarni jamlash (yillik)", "merge:start")],
        [_btn("ℹ️ Yordam", "menu:help")],
    ])


def _collecting_rows() -> list[list[InlineKeyboardButton]]:
    return [
        [_btn("📋 Ro'yxat", "zip:list"), _btn("✅ ZIPni saqlash", "zip:done")],
        [_btn("❌ Bekor qilish", "zip:cancel")],
    ]


def collecting() -> InlineKeyboardMarkup:
    return _kb(_collecting_rows())


def name_file(queue_len: int) -> InlineKeyboardMarkup:
    rows = [[_btn("📎 Asl nomini qoldirish", "file:keep")]]
    if queue_len > 1:
        rows.append([_btn(f"📎 Hammasiga asl nomini qoldirish ({queue_len} ta)", "file:keepall")])
    rows.append([_btn("🗑 Bu faylni qo'shmaslik", "file:skip")])
    return _kb(rows)


def keep_all(queue_len: int) -> InlineKeyboardMarkup:
    return _kb([[_btn(f"📎 Hammasiga asl nomini qoldirish ({queue_len} ta)", "file:keepall")]])


def back_to_list() -> InlineKeyboardMarkup:
    return _kb([[_btn("⬅️ Ro'yxatga", "zip:list")]])


def items_list(names: list[str], limit: int = 40) -> InlineKeyboardMarkup:
    rows = [[_btn(f"{i}. {n[:45]}", f"item:{i - 1}")] for i, n in enumerate(names[:limit], 1)]
    return _kb(rows + _collecting_rows())


def item_actions(idx: int) -> InlineKeyboardMarkup:
    return _kb([
        [_btn("✏️ Nomini o'zgartirish", f"iren:{idx}"), _btn("🗑 O'chirish", f"idel:{idx}")],
        [_btn("⬅️ Ro'yxatga", "zip:list")],
    ])


def archives(entries: list[tuple[str, str]]) -> InlineKeyboardMarkup:
    rows = [[_btn(f"📦 {label[:50]}", f"arc:{key}")] for label, key in entries]
    rows.append([_btn("🗂 Jamlash (yillik)", "merge:start"), _btn("⬅️ Menyu", "menu:home")])
    return _kb(rows)


def archive_card(key: str) -> InlineKeyboardMarkup:
    return _kb([
        [_btn("⬇️ Yuklab olish", f"arcdl:{key}"), _btn("📄 Tarkibi", f"arcls:{key}")],
        [_btn("➕ Fayl qo'shish", f"arcadd:{key}"), _btn("✏️ Nomini o'zgartirish", f"arcren:{key}")],
        [_btn("🗑 O'chirish", f"arcdel:{key}")],
        [_btn("⬅️ Arxivlar", "menu:archives")],
    ])


def confirm_delete(key: str) -> InlineKeyboardMarkup:
    return _kb([[_btn("✅ Ha, o'chirilsin", f"arcdelok:{key}"), _btn("↩️ Yo'q", f"arc:{key}")]])


def merge_select(entries: list[tuple[str, str]], selected: set[str]) -> InlineKeyboardMarkup:
    rows = [
        [_btn(f"{'✅' if key in selected else '⬜'} {label[:48]}", f"msel:{key}")]
        for label, key in entries
    ]
    rows.append([_btn(f"➡️ Davom etish ({len(selected)} ta)", "merge:next")])
    rows.append([_btn("❌ Bekor qilish", "merge:cancel")])
    return _kb(rows)
