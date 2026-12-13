import pytest

from bot.translit import convert, convert_segments, text_stats


@pytest.mark.parametrize(
    ("old", "new"),
    [
        # old Latin, every apostrophe people type
        ("oʻzbek", "özbek"),
        ("o'zbek", "özbek"),
        ("o‘zbek", "özbek"),
        ("o’zbek", "özbek"),
        ("o`zbek", "özbek"),
        ("togʻ", "toğ"),
        ("bog'", "boğ"),
        ("shahar", "şahar"),
        ("choy", "çoy"),
        ("ming", "ming"),
        ("Oʻzbekiston", "Özbekiston"),
        ("OʻZBEKISTON", "ÖZBEKISTON"),
        ("Shahar", "Şahar"),
        ("SHAHAR", "ŞAHAR"),
        ("Chorshanba", "Çorşanba"),
        ("Gʻulom", "Ğulom"),
        ("mashhur", "maşhur"),
        ("qoʻshiq", "qöşiq"),
        # tutuq belgisi (ʼ) is kept
        ("taʼlim", "taʼlim"),
        ("maʼno", "maʼno"),
    ],
)
def test_old_latin(old, new):
    assert convert(old) == new


@pytest.mark.parametrize(
    ("cyr", "new"),
    [
        ("Ўзбекистон", "Özbekiston"),
        ("ўзбек", "özbek"),
        ("тоғ", "toğ"),
        ("шаҳар", "şahar"),
        ("чой", "çoy"),
        ("ҳаво", "havo"),
        ("қишлоқ", "qişloq"),
        ("хат", "xat"),
        ("жон", "jon"),
        ("ер", "yer"),
        ("Ер", "Yer"),
        ("келди", "keldi"),
        ("поезд", "poyezd"),
        ("ёз", "yoz"),
        ("юз", "yuz"),
        ("Янги", "Yangi"),
        ("ЯНГИ", "YANGI"),
        ("маъно", "maʼno"),
        ("объект", "obyekt"),
        ("цирк", "sirk"),
        ("милиция", "militsiya"),
        ("Тошкент", "Toşkent"),
        ("ТОШКЕНТ", "TOŞKENT"),
        ("Исҳоқ", "Ishoq"),
    ],
)
def test_cyrillic(cyr, new):
    assert convert(cyr) == new


def test_sentence():
    assert convert("Ассалому алайкум! Бугун ҳаво жуда яхши.") == "Assalomu alaykum! Bugun havo juda yaxşi."
    assert convert("Men O'zbekistonda yashayman, Toshkent shahrida.") == "Men Özbekistonda yaşayman, Toşkent şahrida."


def test_quotes_are_not_okina():
    # A closing quote after o is a quote, not oʻ.
    assert convert("U 'radio' dedi") == "U 'radio' dedi"


def test_already_new_alphabet_is_unchanged():
    text = "Özbekiston, Toşkent şahri, çoy, toğ"
    assert convert(text) == text


def test_urls_mentions_emails_are_kept():
    text = "Sayt: https://shop.uz/chegirma, @shoh_bot, ch@shosh.uz"
    assert convert(text) == "Sayt: https://shop.uz/chegirma, @shoh_bot, ch@shosh.uz"


def test_segments_keep_split_and_join_digraphs():
    # "s" | "h" split across two Word runs is still one letter.
    assert convert_segments(["Tos", "hkent"]) == ["Toş", "kent"]
    assert convert_segments(["o", "ʻzbek"]) == ["ö", "zbek"]
    assert convert_segments(["", "choy", ""]) == ["", "çoy", ""]


def test_stats():
    stats = text_stats("Salom, dunyo! Bugun oʻqishga bordim. Ha")
    assert stats == {"chars": 39, "chars_no_spaces": 34, "words": 6, "sentences": 3}


def test_stats_empty_and_cyrillic():
    assert text_stats("")["words"] == 0
    assert text_stats("Бу ўзбекча гап.")["words"] == 3
