from bot.naming import clean_segment, inner_path, unique, zip_file_name


def test_zip_name_adds_extension_once():
    assert zip_file_name("2026 Noyabr hisobot") == "2026 Noyabr hisobot.zip"
    assert zip_file_name("Arxiv.ZIP") == "Arxiv.zip"


def test_zip_name_rejects_empty_and_strips_bad_chars():
    assert zip_file_name("   ") is None
    assert zip_file_name('a/b:c*?') == "a_b_c__.zip"


def test_inner_path_keeps_extension_and_folders():
    assert inner_path("Noyabr bayoni", "x.docx") == "Noyabr bayoni.docx"
    assert inner_path("Hisobot.xlsx", "x.xlsx") == "Hisobot.xlsx"
    assert inner_path("Bayonnomalar/Noyabr", "x.pdf") == "Bayonnomalar/Noyabr.pdf"


def test_inner_path_blocks_traversal():
    assert inner_path("../../etc/passwd", "x.txt") == "etc/passwd.txt"
    assert inner_path("/..//", "x.txt") is None


def test_uzbek_apostrophes_survive():
    assert clean_segment("Ish rejasi bajarilishi (o'g'il)") == "Ish rejasi bajarilishi (o'g'il)"


def test_unique_is_case_insensitive():
    assert unique("a.xlsx", ["A.xlsx"]) == "a (2).xlsx"
    assert unique("a.xlsx", ["a.xlsx", "a (2).xlsx"]) == "a (3).xlsx"
    assert unique("b.xlsx", ["a.xlsx"]) == "b.xlsx"
