"""Set every piece of text in a Word document to one font and size (Times New Roman, 14 pt).

Only Word formats are offered this: it is the usual requirement for official documents,
while spreadsheets and slides would lose their layout at a fixed 14 pt.
"""

from __future__ import annotations

import asyncio
import re
import tempfile
import zipfile
from pathlib import Path

from lxml import etree

from bot.files import LEGACY_EXTS, ConversionError, via_ooxml

FONT = "Times New Roman"
SIZE_PT = 14
WORD_EXTS = {".docx", ".doc", ".rtf", ".odt"}

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
_W = f"{{{W_NS}}}"

_PARTS = re.compile(r"word/(document|styles|header\d*|footer\d*|footnotes|endnotes|comments)\.xml")
# Glyphs in these fonts are pictures (bullets, ticks, arrows); another font would turn them into garbage.
_SYMBOL_FONTS = re.compile(r"symbol|wingdings|webdings|marlett", re.IGNORECASE)

# Child order of <w:rPr> required by the schema (Word refuses files that break it).
# ins/del/moveFrom/moveTo only occur in a paragraph mark's rPr; rPrChange always comes last.
_RPR_ORDER = [
    "ins",
    "del",
    "moveFrom",
    "moveTo",
    "rStyle",
    "rFonts",
    "b",
    "bCs",
    "i",
    "iCs",
    "caps",
    "smallCaps",
    "strike",
    "dstrike",
    "outline",
    "shadow",
    "emboss",
    "imprint",
    "noProof",
    "snapToGrid",
    "vanish",
    "webHidden",
    "color",
    "spacing",
    "w",
    "kern",
    "position",
    "sz",
    "szCs",
    "highlight",
    "u",
    "effect",
    "bdr",
    "shd",
    "fitText",
    "vertAlign",
    "rtl",
    "cs",
    "em",
    "lang",
    "eastAsianLayout",
    "specVanish",
    "oMath",
    "rPrChange",
]
_RANK = {f"{_W}{name}": i for i, name in enumerate(_RPR_ORDER)}


def _child(rpr: etree._Element, name: str) -> etree._Element:
    """Return rpr's <w:name>, inserting it at its schema position if missing."""
    tag = f"{_W}{name}"
    found = rpr.find(tag)
    if found is not None:
        return found
    new = etree.Element(tag)
    rank = _RANK[tag]
    for i, sibling in enumerate(rpr):
        if _RANK.get(sibling.tag, len(_RPR_ORDER)) > rank:
            rpr.insert(i, new)
            return new
    rpr.append(new)
    return new


def _is_symbol_run(rpr: etree._Element) -> bool:
    fonts = rpr.find(f"{_W}rFonts")
    if fonts is None:
        return False
    return any(_SYMBOL_FONTS.search(v) for k, v in fonts.attrib.items() if not k.endswith("Theme"))


def _apply(rpr: etree._Element) -> None:
    if _is_symbol_run(rpr):
        return
    fonts = _child(rpr, "rFonts")
    for attr in list(fonts.attrib):
        if attr.endswith("Theme"):  # a theme font would win over the explicit one
            del fonts.attrib[attr]
    for attr in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(f"{_W}{attr}", FONT)
    half_points = str(SIZE_PT * 2)
    _child(rpr, "sz").set(f"{_W}val", half_points)
    _child(rpr, "szCs").set(f"{_W}val", half_points)


def _ensure_rpr(parent: etree._Element) -> etree._Element:
    rpr = parent.find(f"{_W}rPr")
    if rpr is None:
        rpr = etree.Element(f"{_W}rPr")
        parent.insert(0, rpr)
    return rpr


def _fix_part(data: bytes, is_styles: bool) -> bytes:
    root = etree.fromstring(data)
    for rpr in list(root.iter(f"{_W}rPr")):
        _apply(rpr)
    # Runs without their own properties take them from styles and defaults; give them their own too.
    for run in root.iter(f"{_W}r"):
        _apply(_ensure_rpr(run))
    if is_styles:
        defaults = root.find(f"{_W}docDefaults")
        if defaults is None:
            defaults = etree.Element(f"{_W}docDefaults")
            root.insert(0, defaults)
        rpr_default = defaults.find(f"{_W}rPrDefault")
        if rpr_default is None:
            rpr_default = etree.Element(f"{_W}rPrDefault")
            defaults.insert(0, rpr_default)
        _apply(_ensure_rpr(rpr_default))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def set_docx_font(src: Path, dst: Path, kind: str = "docx") -> None:
    try:
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                match = _PARTS.fullmatch(info.filename)
                if match:
                    data = _fix_part(data, is_styles=match.group(1) == "styles")
                zout.writestr(info, data)
    except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError) as exc:
        raise ConversionError("damaged or password-protected file") from exc


async def set_font_file(src: Path, filename: str) -> Path:
    """Apply the font to src (a Word file named filename); return the new file, next to src."""
    ext = Path(filename).suffix.lower()
    if ext not in WORD_EXTS:
        raise ValueError(f"not a Word document: {ext}")
    dst = src.parent / "font" / filename
    dst.parent.mkdir()
    if ext == ".docx":
        await asyncio.to_thread(set_docx_font, src, dst)
    else:
        assert LEGACY_EXTS[ext][0] == "docx"
        work = Path(tempfile.mkdtemp(dir=src.parent))
        await via_ooxml(src, dst, work, set_docx_font)
    return dst
