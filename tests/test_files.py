import shutil
from pathlib import Path

import docx
import openpyxl
import pptx
import pytest

from bot.files import convert_file, output_name

needs_libreoffice = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")


def _upload(tmp_path: Path, name: str, data: bytes | None = None) -> Path:
    src = tmp_path / f"input{Path(name).suffix}"
    if data is not None:
        src.write_bytes(data)
    return src


def test_output_name():
    assert output_name("Hisobot_o'zbek.docx") == "Hisobot_özbek.docx"
    assert output_name("шартнома.xlsx") == "şartnoma.xlsx"


async def test_txt_utf8(tmp_path):
    src = _upload(tmp_path, "a.txt", "Toshkent shahri\nЧой ичдик".encode())
    out = await convert_file(src, "a.txt")
    assert out.read_text("utf-8") == "Toşkent şahri\nÇoy içdik"


async def test_txt_cp1251(tmp_path):
    src = _upload(tmp_path, "a.txt", "Шаҳар".replace("ҳ", "х").encode("cp1251"))
    out = await convert_file(src, "a.txt")
    assert out.read_text("utf-8") == "Şaxar"


async def test_srt_keeps_timecodes_and_tags(tmp_path):
    srt = "1\n00:00:01,000 --> 00:00:02,500\n<i>Choy ichamizmi?</i>\n"
    out = await convert_file(_upload(tmp_path, "a.srt", srt.encode()), "a.srt")
    assert out.read_text() == "1\n00:00:01,000 --> 00:00:02,500\n<i>Çoy içamizmi?</i>\n"


async def test_html_keeps_markup(tmp_path):
    page = '<p class="shirin">Shahar</p><script>var ch = "sh";</script><a href="https://sh.uz">choy</a>'
    out = await convert_file(_upload(tmp_path, "a.html", page.encode()), "a.html")
    assert out.read_text() == '<p class="shirin">Şahar</p><script>var ch = "sh";</script><a href="https://sh.uz">çoy</a>'


async def test_ass_converts_only_dialogue_text(tmp_path):
    ass = "Style: Shrift,Arial\nDialogue: 0,0:00:01.00,0:00:02.00,Shrift,,0,0,0,,{\\an8}Choy\n"
    out = await convert_file(_upload(tmp_path, "a.ass", ass.encode()), "a.ass")
    assert out.read_text() == "Style: Shrift,Arial\nDialogue: 0,0:00:01.00,0:00:02.00,Shrift,,0,0,0,,{\\an8}Çoy\n"


async def test_md_keeps_code(tmp_path):
    md = "# Shahar\n\n`ls -sh` va\n```\nchmod\n```\nchoy"
    out = await convert_file(_upload(tmp_path, "a.md", md.encode()), "a.md")
    assert out.read_text() == "# Şahar\n\n`ls -sh` va\n```\nchmod\n```\nçoy"


def _make_docx(path: Path) -> None:
    d = docx.Document()
    p = d.add_paragraph()
    p.add_run("Tos").bold = True
    p.add_run("hkent ")
    p.add_run("oʻzbek").italic = True
    d.add_paragraph("Ўзбекистон")
    table = d.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "choy"
    d.sections[0].header.paragraphs[0].text = "Sharq"
    d.save(path)


async def test_docx_keeps_formatting(tmp_path):
    src = _upload(tmp_path, "a.docx")
    _make_docx(src)
    out = await convert_file(src, "a.docx")
    d = docx.Document(out)
    runs = d.paragraphs[0].runs
    assert [r.text for r in runs] == ["Toş", "kent ", "özbek"]
    assert runs[0].bold and runs[2].italic
    assert d.paragraphs[1].text == "Özbekiston"
    assert d.tables[0].cell(0, 0).text == "çoy"
    assert d.sections[0].header.paragraphs[0].text == "Şarq"


async def test_pptx(tmp_path):
    src = _upload(tmp_path, "a.pptx")
    prs = pptx.Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Shahar"
    slide.placeholders[1].text = "Чой"
    slide.notes_slide.notes_text_frame.text = "gʻisht"
    prs.save(src)
    out = await convert_file(src, "a.pptx")
    slide = pptx.Presentation(out).slides[0]
    assert slide.shapes.title.text == "Şahar"
    assert slide.placeholders[1].text == "Çoy"
    assert slide.notes_slide.notes_text_frame.text == "ğişt"


async def test_xlsx_keeps_numbers_and_formulas(tmp_path):
    src = _upload(tmp_path, "a.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Shahar"
    ws["A1"] = "Toshkent"
    ws["B1"] = 42
    ws["C1"] = "=B1*2"
    ws["A2"] = "Ҳисобот"
    wb.save(src)
    out = await convert_file(src, "a.xlsx")
    ws = openpyxl.load_workbook(out).active
    assert ws.title == "Shahar"  # sheet names are left alone: formulas refer to them
    assert ws["A1"].value == "Toşkent"
    assert ws["B1"].value == 42
    assert ws["C1"].value == "=B1*2"
    assert ws["A2"].value == "Hisobot"


@needs_libreoffice
async def test_doc_round_trip(tmp_path):
    import subprocess

    made = tmp_path / "made"
    made.mkdir()
    _make_docx(made / "src.docx")
    subprocess.run(  # noqa: ASYNC221 - test setup
        ["soffice", f"-env:UserInstallation={(tmp_path / 'p').as_uri()}", "--headless",
         "--convert-to", "doc", "--outdir", str(made), str(made / "src.docx")],
        check=True, capture_output=True, timeout=180,
    )
    src = _upload(tmp_path, "a.doc", (made / "src.doc").read_bytes())
    out = await convert_file(src, "Hujjat.doc")
    assert out.name == "Hujjat.doc"
    assert out.read_bytes()[:8] == bytes.fromhex("d0cf11e0a1b11ae1")  # still an old binary Word file
    check = tmp_path / "check"
    check.mkdir()
    subprocess.run(  # noqa: ASYNC221 - test setup
        ["soffice", f"-env:UserInstallation={(tmp_path / 'p').as_uri()}", "--headless",
         "--convert-to", "docx", "--outdir", str(check), str(out)],
        check=True, capture_output=True, timeout=180,
    )
    text = "\n".join(p.text for p in docx.Document(check / "Hujjat.docx").paragraphs)
    assert "Toşkent özbek" in text and "Özbekiston" in text


async def test_unsupported(tmp_path):
    with pytest.raises(ValueError):
        await convert_file(_upload(tmp_path, "a.exe", b"x"), "a.exe")
