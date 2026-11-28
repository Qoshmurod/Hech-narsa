"""Turning free-form user text into safe file names."""

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

_FORBIDDEN = re.compile(r'[\\:*?"<>|\x00-\x1f]')
MAX_SEGMENT = 100


def clean_segment(text: str) -> str:
    """Make one path segment safe on Windows, macOS and Linux."""
    text = _FORBIDDEN.sub("_", text)
    text = re.sub(r"\s+", " ", text).strip().strip(".").strip()
    return text[:MAX_SEGMENT].strip()


def zip_file_name(text: str) -> str | None:
    """'2026 Noyabr hisobot' -> '2026 Noyabr hisobot.zip'. None if nothing usable."""
    name = clean_segment(text.replace("/", "_"))
    if name.lower().endswith(".zip"):
        name = name[:-4].strip()
    return f"{name}.zip" if name else None


def inner_path(text: str, original_filename: str) -> str | None:
    """Path of a file inside the ZIP.

    'Bayonnomalar/Noyabr bayoni' + 'x.docx' -> 'Bayonnomalar/Noyabr bayoni.docx'.
    The original extension is appended when the user leaves it out.
    """
    parts = [clean_segment(p) for p in text.replace("\\", "/").split("/")]
    parts = [p for p in parts if p]
    if not parts:
        return None
    ext = PurePosixPath(original_filename).suffix
    if ext and not parts[-1].lower().endswith(ext.lower()):
        parts[-1] += ext
    return "/".join(parts)


def unique(name: str, taken: Iterable[str]) -> str:
    """Add ' (2)', ' (3)'... until the name does not clash (case-insensitive)."""
    taken_lower = {t.lower() for t in taken}
    if name.lower() not in taken_lower:
        return name
    p = PurePosixPath(name)
    stem, suffix = str(p.with_suffix("")), p.suffix
    i = 2
    while f"{stem} ({i}){suffix}".lower() in taken_lower:
        i += 1
    return f"{stem} ({i}){suffix}"
