import zipfile
from pathlib import Path


def build_zip(target: Path, items: list[tuple[Path, str]]) -> Path:
    """Write (source file, name inside the ZIP) pairs into target atomically."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    with zipfile.ZipFile(part, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, arcname in items:
            zf.write(src, arcname)
    part.replace(target)
    return target
