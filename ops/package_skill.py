"""Pack the installable Skill as a reproducible, root-level UTF-8 ZIP."""

import argparse
import io
import sys
import zipfile
from pathlib import Path


def pack(folder):
    folder = folder.resolve()
    if not (folder / "SKILL.md").is_file():
        raise ValueError("The Skill directory must contain SKILL.md.")
    entries = sorted(folder.rglob("*"))
    if any(p.is_symlink() for p in entries):
        raise ValueError("The competition package cannot contain symlinks.")
    files = [p for p in entries if p.is_file()]
    if len(files) > 50 or sum(p.stat().st_size for p in files) > 2_000_000:
        raise ValueError("The Skill exceeds the competition package limits.")
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        for path in files:
            data = path.read_bytes()
            data.decode("utf-8")
            if len(data) > 500_000 or b"\0" in data:
                raise ValueError(f"Invalid text resource: {path.name}")
            item = zipfile.ZipInfo(path.relative_to(folder).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, data, compress_type=zipfile.ZIP_DEFLATED)
    return result.getvalue()


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parents[1]
    parser.add_argument("--source", default=root / "submission", type=Path)
    parser.add_argument("--out", default=root / "dist/latex-evidence-build-1.9.2.zip", type=Path)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.source.resolve()):
        parser.error("The ZIP must be outside the Skill directory.")
    data = pack(args.source)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(data)
    print(f"{len(data)} bytes: {args.out}")
