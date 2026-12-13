"""User-facing bot messages (Uzbek)."""

FORMATS = ".doc, .docx, .rtf, .odt, .xls, .xlsx, .ods, .ppt, .pptx, .odp, .txt, .md, .csv, .html, .srt, .vtt, .ass"

START = (
    "Menga eski oʻzbek lotin yoki kirill alifbosida matn yuboring, "
    "men uni yangi alifboga oʻtkazib beraman.\n\n"
    "<b>oʻ → ö, gʻ → ğ, sh → ş, ch → ç</b> (ng oʻzgarmaydi)\n\n"
    f"Fayl ham yuborishingiz mumkin: {FORMATS}. Formatlash saqlanadi.\n\n"
    "/hisob <i>matn</i> — belgilar, soʻzlar va gaplar soni "
    "(biror xabarga javoban ham yuborish mumkin).\n\n"
    "Istalgan chatda: <code>@{username} matn</code>"
)

UNCHANGED = "Matnda oʻzgartiriladigan harf topilmadi."
UNSUPPORTED = f"Bu fayl turi qoʻllab-quvvatlanmaydi.\nQabul qilinadigan turlar: {FORMATS}"
TOO_BIG = "Fayl juda katta. Eng koʻpi bilan {limit} MB boʻlishi kerak."
WORKING = "⏳ Fayl oʻgirilmoqda…"
DONE = "✅ Yangi alifboda"
FAILED = "Faylni oʻgirib boʻlmadi: u buzilgan yoki parol bilan himoyalangan boʻlishi mumkin."
NO_TEXT = "Faqat matn yoki fayl yuboring."

HISOB_USAGE = "Foydalanish: /hisob <i>matn</i> yoki biror xabarga javoban /hisob yuboring."
HISOB = (
    "📊 <b>Hisob</b>\n"
    "Belgilar: <b>{chars}</b>\n"
    "Boʻshliqsiz belgilar: <b>{chars_no_spaces}</b>\n"
    "Soʻzlar: <b>{words}</b>\n"
    "Gaplar: <b>{sentences}</b>"
)

FONT_BUTTON = "🔤 Times New Roman, 14 pt qilish"
FONT_WORKING = "Shrift oʻzgartirilmoqda…"
FONT_DONE = "✅ Yangi alifboda, Times New Roman, 14 pt"
FONT_EXPIRED = "Bu tugmaning muddati oʻtgan. Faylni qaytadan yuboring."

INLINE_TITLE = "Yangi alifboda"
