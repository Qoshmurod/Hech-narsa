import shutil
import zipfile
from collections.abc import Callable, Sequence
from pathlib import Path, PurePosixPath
from typing import TypeVar

T = TypeVar("T")
_CHUNK = 1024 * 1024


def _zip(path: Path, mode: str) -> zipfile.ZipFile:
    return zipfile.ZipFile(path, mode, compression=zipfile.ZIP_DEFLATED, allowZip64=True)


def build_zip(target: Path, items: list[tuple[Path, str]]) -> Path:
    """Write (source file, name inside the ZIP) pairs into target atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    with _zip(part, "w") as zf:
        for src, arcname in items:
            zf.write(src, arcname)
    part.replace(target)
    return target


def append_zip(target: Path, items: list[tuple[Path, str]]) -> Path:
    """Add files to an existing ZIP without risking the original if something fails."""
    part = target.with_name(target.name + ".part")
    shutil.copyfile(target, part)
    with _zip(part, "a") as zf:
        for src, arcname in items:
            zf.write(src, arcname)
    part.replace(target)
    return target


def entries(path: Path) -> list[zipfile.ZipInfo]:
    with zipfile.ZipFile(path) as zf:
        return [i for i in zf.infolist() if not i.is_dir()]


def _copy_entry(zin: zipfile.ZipFile, info: zipfile.ZipInfo, zout: zipfile.ZipFile, arcname: str) -> None:
    new = zipfile.ZipInfo(arcname, date_time=info.date_time)
    new.compress_type = zipfile.ZIP_DEFLATED
    with zin.open(info) as r, zout.open(new, "w", force_zip64=True) as w:
        shutil.copyfileobj(r, w, _CHUNK)


def merge_zips(target: Path, sources: list[tuple[Path, str]]) -> Path:
    """Put the contents of each (zip, folder) pair into target under that folder."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    with _zip(part, "w") as zout:
        for src, folder in sources:
            with zipfile.ZipFile(src) as zin:
                for info in zin.infolist():
                    if not info.is_dir():
                        _copy_entry(zin, info, zout, f"{folder}/{info.filename}")
    part.replace(target)
    return target


def group_by_size(items: Sequence[T], size: Callable[[T], int], max_bytes: int) -> list[list[T]]:
    """Split items into consecutive groups whose total size stays under max_bytes.

    An item bigger than max_bytes gets a group of its own.
    """
    groups: list[list[T]] = []
    current: list[T] = []
    used = 0
    for item in items:
        s = size(item)
        if current and used + s > max_bytes:
            groups.append(current)
            current, used = [], 0
        current.append(item)
        used += s
    if current:
        groups.append(current)
    return groups


def split_zip(src: Path, out_dir: Path, max_bytes: int) -> list[Path]:
    """Re-pack a big ZIP into standalone parts '<name> (1-qism).zip', ... each under max_bytes."""
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = PurePosixPath(src.name).stem
    parts: list[Path] = []
    with zipfile.ZipFile(src) as zin:
        infos = [i for i in zin.infolist() if not i.is_dir()]
        groups = group_by_size(infos, lambda i: i.compress_size, max_bytes)
        for n, group in enumerate(groups, 1):
            path = out_dir / f"{stem} ({n}-qism).zip"
            with _zip(path, "w") as zout:
                for info in group:
                    _copy_entry(zin, info, zout, info.filename)
            parts.append(path)
    return parts
