import shutil
import subprocess
import zipfile
from pathlib import Path

import docx
import pytest
from docx.shared import Pt
from lxml import etree

from bot.fonts import FONT, set_docx_font, set_font_file

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
needs_libreoffice = pytest.mark.skipif(shutil.which("soffice") is None, reason="LibreOffice is not installed")


def _make(path: Path) -> None:
    d = docx.Document()
    d.add_heading("Sarlavha", level=1)  # theme font, 16 pt, from a style
    p = d.add_paragraph()
    r = p.add_run("Arial 11 ")
    r.font.name = "Arial"
    r.font.size = Pt(11)
    r.bold = True
    p.add_run("uslubdan")  # no own properties
    sym = p.add_run("")
    sym.font.name = "Wingdings"
    d.add_table(rows=1, cols=1).cell(0, 0).text = "jadval"
    d.sections[0].footer.paragraphs[0].text = "pastki"
    d.save(path)


def test_docx_every_run_is_set(tmp_path):
    src, dst = tmp_path / "a.docx", tmp_path / "b.docx"
    _make(src)
    set_docx_font(src, dst)
    d = docx.Document(dst)

    runs = [r for p in d.paragraphs for r in p.runs]
    runs += [r for p in d.tables[0].cell(0, 0).paragraphs for r in p.runs]
    runs += [r for p in d.sections[0].footer.paragraphs for r in p.runs]
    texts = {r.text: (r.font.name, r.font.size.pt if r.font.size else None) for r in runs}
    assert texts["Sarlavha"] == (FONT, 14.0)
    assert texts["Arial 11 "] == (FONT, 14.0)
    assert texts["uslubdan"] == (FONT, 14.0)
    assert texts["jadval"] == (FONT, 14.0)
    assert texts["pastki"] == (FONT, 14.0)
    # bold survives, the symbol run keeps its font
    assert next(r for r in runs if r.text == "Arial 11 ").bold
    assert texts[""] == ("Wingdings", None)


def test_docx_theme_fonts_removed_and_defaults_set(tmp_path):
    src, dst = tmp_path / "a.docx", tmp_path / "b.docx"
    _make(src)
    set_docx_font(src, dst)
    with zipfile.ZipFile(dst) as z:
        styles = etree.fromstring(z.read("word/styles.xml"))
    default = styles.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
    fonts = default.find(f"{W}rFonts")
    assert fonts.get(f"{W}ascii") == FONT and fonts.get(f"{W}asciiTheme") is None
    assert default.find(f"{W}sz").get(f"{W}val") == "28"
    for rpr in styles.iter(f"{W}rPr"):
        for f in rpr.iter(f"{W}rFonts"):
            assert not any(k.endswith("Theme") for k in f.attrib)


def test_rpr_child_order_is_valid(tmp_path):
    src, dst = tmp_path / "a.docx", tmp_path / "b.docx"
    _make(src)
    set_docx_font(src, dst)
    with zipfile.ZipFile(dst) as z:
        doc = etree.fromstring(z.read("word/document.xml"))
    for rpr in doc.iter(f"{W}rPr"):
        names = [c.tag.removeprefix(W) for c in rpr]
        if "b" in names:
            assert names.index("rFonts") < names.index("b") < names.index("sz") < names.index("szCs")


async def test_set_font_file_docx(tmp_path):
    src = tmp_path / "input.docx"
    _make(src)
    out = await set_font_file(src, "Hujjat.docx")
    assert out.name == "Hujjat.docx"
    assert docx.Document(out).paragraphs[1].runs[0].font.name == FONT


async def test_set_font_file_rejects_non_word(tmp_path):
    with pytest.raises(ValueError):
        await set_font_file(tmp_path / "input.xlsx", "a.xlsx")


@needs_libreoffice
async def test_set_font_file_doc(tmp_path):
    made = tmp_path / "made"
    made.mkdir()
    _make(made / "src.docx")
    profile = f"-env:UserInstallation={(tmp_path / 'p').as_uri()}"
    subprocess.run(  # noqa: ASYNC221 - test setup
        ["soffice", profile, "--headless", "--convert-to", "doc", "--outdir", str(made), str(made / "src.docx")],
        check=True, capture_output=True, timeout=180,
    )
    src = tmp_path / "input.doc"
    src.write_bytes((made / "src.doc").read_bytes())
    out = await set_font_file(src, "Hujjat.doc")
    check = tmp_path / "check"
    check.mkdir()
    subprocess.run(  # noqa: ASYNC221 - test setup
        ["soffice", profile, "--headless", "--convert-to", "docx", "--outdir", str(check), str(out)],
        check=True, capture_output=True, timeout=180,
    )
    para = docx.Document(check / "Hujjat.docx").paragraphs[1]
    run = para.runs[0]
    # LibreOffice may move a font every run shares into the paragraph style.
    assert (run.font.name or para.style.font.name) == FONT
    assert (run.font.size or para.style.font.size).pt == 14.0
