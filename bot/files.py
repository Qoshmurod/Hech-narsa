"""Convert whole files to the new alphabet, keeping their formatting.

* Office Open XML (.docx, .pptx, .xlsx): only the text nodes inside the zip are rewritten.
* Older / other office formats (.doc, .xls, .ppt, .rtf, .odt, .ods, .odp): LibreOffice turns
  them into Office Open XML, the text is converted, and LibreOffice turns them back.
* Plain-text formats: decoded, converted (markup and timecodes left alone), saved as UTF-8.
"""

from __future__ import annotations

import asyncio
import re
import shutil
import tempfile
import uuid
import zipfile
from collections.abc import Callable
from pathlib import Path

from lxml import etree

from bot.translit import convert, convert_segments

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
S_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

TEXT_EXTS = {".txt", ".md", ".csv", ".srt", ".vtt", ".ass", ".ssa", ".html", ".htm"}
OOXML_EXTS = {".docx", ".pptx", ".xlsx"}
# Extension → (Office Open XML type to work in, LibreOffice filter to convert back with).
LEGACY_EXTS = {
    ".doc": ("docx", "doc:MS Word 97"),
    ".rtf": ("docx", "rtf:Rich Text Format"),
    ".odt": ("docx", "odt:writer8"),
    ".xls": ("xlsx", "xls:MS Excel 97"),
    ".ods": ("xlsx", "ods:calc8"),
    ".ppt": ("pptx", "ppt:MS PowerPoint 97"),
    ".odp": ("pptx", "odp:impress8"),
}
SUPPORTED_EXTS = TEXT_EXTS | OOXML_EXTS | set(LEGACY_EXTS)

LIBREOFFICE_TIMEOUT = 180
# One LibreOffice process is memory-heavy; do not start many at once.
_lo_slots = asyncio.Semaphore(2)


class ConversionError(Exception):
    """The file could not be converted (damaged, password-protected, LibreOffice failure)."""


# --------------------------------------------------------------------------- Office Open XML

# (part name pattern, text tag, paragraph-level tags, tags whose text is not visible text)
_OOXML_RULES: dict[str, tuple[re.Pattern[str], str, tuple[str, ...], tuple[str, ...]]] = {
    "docx": (
        re.compile(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml"),
        f"{{{W_NS}}}t",
        (f"{{{W_NS}}}p",),
        (),
    ),
    "pptx": (
        re.compile(
            r"ppt/(slides/slide\d+|notesSlides/notesSlide\d+|slideLayouts/slideLayout\d+"
            r"|slideMasters/slideMaster\d+|diagrams/data\d+)\.xml"
        ),
        f"{{{A_NS}}}t",
        (f"{{{A_NS}}}p",),
        (),
    ),
    "xlsx": (
        re.compile(r"xl/(sharedStrings|worksheets/sheet\d+|comments\d*)\.xml"),
        f"{{{S_NS}}}t",
        (f"{{{S_NS}}}si", f"{{{S_NS}}}is", f"{{{S_NS}}}text"),
        (f"{{{S_NS}}}rPh",),  # phonetic hints
    ),
}


def _convert_xml_part(data: bytes, text_tag: str, para_tags: tuple[str, ...], skip_tags: tuple[str, ...]) -> bytes:
    root = etree.fromstring(data)
    groups: dict[int, list[etree._Element]] = {}
    order: list[int] = []
    for node in root.iter(text_tag):
        para = None
        skip = False
        for anc in node.iterancestors():
            if anc.tag in skip_tags:
                skip = True
                break
            if anc.tag in para_tags:
                para = anc
                break
        if skip:
            continue
        key = id(para) if para is not None else id(node)
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(node)

    changed = False
    for key in order:
        nodes = groups[key]
        old = [n.text or "" for n in nodes]
        new = convert_segments(old)
        for n, before, after in zip(nodes, old, new):
            if before != after:
                n.text = after
                changed = True
    if not changed:
        return data
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def convert_ooxml(src: Path, dst: Path, kind: str) -> None:
    pattern, text_tag, para_tags, skip_tags = _OOXML_RULES[kind]
    try:
        with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if pattern.fullmatch(info.filename):
                    data = _convert_xml_part(data, text_tag, para_tags, skip_tags)
                zout.writestr(info, data)
    except (zipfile.BadZipFile, etree.XMLSyntaxError, KeyError) as exc:
        # Password-protected Office files are not zips at all.
        raise ConversionError("damaged or password-protected file") from exc


# --------------------------------------------------------------------------- plain text


def _decode(raw: bytes) -> tuple[str, str]:
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8"), "utf-8-sig"
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16"), "utf-16"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        # Old Windows Cyrillic files are cp1251; it decodes any byte, so it goes last.
        return raw.decode("cp1251"), "utf-8"


_TAG_RE = re.compile(r"(<[^>]*>)")
_HTML_SKIP_RE = re.compile(r"(<(script|style)\b.*?</\2\s*>)", re.IGNORECASE | re.DOTALL)
_ASS_OVERRIDE_RE = re.compile(r"(\{[^}]*\})")
_MD_CODE_RE = re.compile(r"(```.*?```|`[^`\n]*`)", re.DOTALL)


def _convert_outside(text: str, pattern: re.Pattern[str], fn: Callable[[str], str] = convert) -> str:
    """Apply fn only to the parts of text that pattern does not match.

    pattern's first group must be the whole match; re.split puts every group of a match
    between the plain pieces, so the loop steps over all of them.
    """
    parts = pattern.split(text)
    step = 1 + pattern.groups
    out = []
    for i in range(0, len(parts), step):
        out.append(fn(parts[i]))
        if i + 1 < len(parts):
            out.append(parts[i + 1])
    return "".join(out)


def _convert_html(text: str) -> str:
    return _convert_outside(text, _HTML_SKIP_RE, lambda piece: _convert_outside(piece, _TAG_RE))


def _convert_ass(text: str) -> str:
    lines = []
    for line in text.splitlines(keepends=True):
        if line.startswith("Dialogue:"):
            # Dialogue: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
            head, sep, body = _split_after_commas(line, 9)
            line = head + sep + _convert_outside(body, _ASS_OVERRIDE_RE)
        lines.append(line)
    return "".join(lines)


def _split_after_commas(line: str, n: int) -> tuple[str, str, str]:
    pos = -1
    for _ in range(n):
        pos = line.find(",", pos + 1)
        if pos == -1:
            return line, "", ""
    return line[:pos], ",", line[pos + 1 :]


_TEXT_CONVERTERS: dict[str, Callable[[str], str]] = {
    ".html": _convert_html,
    ".htm": _convert_html,
    ".srt": lambda t: _convert_outside(t, _TAG_RE),
    ".vtt": lambda t: _convert_outside(t, _TAG_RE),
    ".ass": _convert_ass,
    ".ssa": _convert_ass,
    ".md": lambda t: _convert_outside(t, _MD_CODE_RE),
}


def convert_text_file(src: Path, dst: Path) -> None:
    text, encoding = _decode(src.read_bytes())
    converter = _TEXT_CONVERTERS.get(src.suffix.lower(), convert)
    dst.write_bytes(converter(text).encode(encoding))


# --------------------------------------------------------------------------- LibreOffice


async def _soffice(src: Path, outdir: Path, target: str, workdir: Path) -> Path:
    profile = workdir / f"lo-profile-{uuid.uuid4().hex}"
    cmd = [
        "soffice",
        f"-env:UserInstallation={profile.as_uri()}",
        "--headless",
        "--norestore",
        "--convert-to",
        target,
        "--outdir",
        str(outdir),
        str(src),
    ]
    async with _lo_slots:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        try:
            _, err = await asyncio.wait_for(proc.communicate(), LIBREOFFICE_TIMEOUT)
        except TimeoutError:
            proc.kill()
            await proc.wait()
            raise ConversionError("LibreOffice timed out") from None
    shutil.rmtree(profile, ignore_errors=True)
    ext = target.split(":", 1)[0]
    result = outdir / f"{src.stem}.{ext}"
    if proc.returncode != 0 or not result.exists():
        raise ConversionError(f"LibreOffice failed: {err.decode(errors='replace').strip()[:300]}")
    return result


async def via_ooxml(src: Path, dst: Path, workdir: Path, transform: Callable[[Path, Path, str], None]) -> None:
    """Turn src into Office Open XML with LibreOffice, apply transform(in, out, kind), turn it back."""
    kind, back_filter = LEGACY_EXTS[src.suffix.lower()]
    step1 = workdir / "step1"
    step2 = workdir / "step2"
    step3 = workdir / "step3"
    for d in (step1, step2, step3):
        d.mkdir()
    ooxml = await _soffice(src, step1, kind, workdir)
    changed = step2 / f"{src.stem}.{kind}"
    await asyncio.to_thread(transform, ooxml, changed, kind)
    result = await _soffice(changed, step3, back_filter, workdir)
    shutil.move(result, dst)


async def convert_legacy(src: Path, dst: Path, workdir: Path) -> None:
    await via_ooxml(src, dst, workdir, convert_ooxml)


# --------------------------------------------------------------------------- entry point


def output_name(filename: str) -> str:
    """The converted file keeps its extension; its name is converted too."""
    path = Path(filename)
    return convert(path.stem) + path.suffix


async def convert_file(src: Path, filename: str) -> Path:
    """Convert src (uploaded as filename) and return the path of the result.

    The result lives next to src; the caller removes the whole directory.
    """
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTS:
        raise ValueError(f"unsupported extension: {ext}")
    dst = src.parent / "out" / output_name(filename)
    dst.parent.mkdir()
    if ext in TEXT_EXTS:
        await asyncio.to_thread(convert_text_file, src, dst)
    elif ext in OOXML_EXTS:
        await asyncio.to_thread(convert_ooxml, src, dst, ext[1:])
    else:
        work = Path(tempfile.mkdtemp(dir=src.parent))
        await convert_legacy(src, dst, work)
    return dst
