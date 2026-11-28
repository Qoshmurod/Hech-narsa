import zipfile
from pathlib import Path


def build_zip(target: Path, items: list[tuple[Path, str]]) -> Path:
    """Write (source file, name inside the ZIP) pairs into target atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as zf:
        for src, arcname in items:
            zf.write(src, arcname)
    part.replace(target)
    return target


def split_items(items: list[tuple[Path, str]], max_bytes: int) -> list[list[tuple[Path, str]]]:
    """Group files so that each group's total size stays under max_bytes.

    Office files are already compressed, so the raw size is a safe upper bound
    for the size of the resulting ZIP. A file bigger than max_bytes gets a group of its own.
    """
    groups: list[list[tuple[Path, str]]] = []
    current: list[tuple[Path, str]] = []
    used = 0
    for item in items:
        size = item[0].stat().st_size
        if current and used + size > max_bytes:
            groups.append(current)
            current, used = [], 0
        current.append(item)
        used += size
    if current:
        groups.append(current)
    return groups
