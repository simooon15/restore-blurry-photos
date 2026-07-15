#!/usr/bin/env python3
"""Inspect an image or ZIP and select the highest-resolution readable source."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import ExifTags, Image


SUPPORTED = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic", ".heif"}


def safe_extract_images(archive: Path, destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    extracted: list[Path] = []
    with zipfile.ZipFile(archive) as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member = Path(info.filename)
            if member.suffix.lower() not in SUPPORTED:
                continue
            target = (destination / member).resolve()
            if root not in target.parents:
                raise ValueError(f"Unsafe ZIP path: {info.filename}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            extracted.append(target)
    return extracted


def exif_summary(image: Image.Image) -> dict[str, object]:
    raw = image.getexif()
    wanted = {
        "Make",
        "Model",
        "Orientation",
        "DateTime",
        "DateTimeOriginal",
        "LensModel",
        "ExposureTime",
        "FNumber",
        "ISOSpeedRatings",
        "FocalLength",
    }
    result: dict[str, object] = {}
    for tag_id, value in raw.items():
        name = ExifTags.TAGS.get(tag_id, str(tag_id))
        if name not in wanted:
            continue
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="replace")
        if not isinstance(value, (str, int, float, bool, type(None))):
            value = str(value)
        result[name] = value
    return result


def inspect(path: Path) -> dict[str, object]:
    size_bytes = path.stat().st_size
    with Image.open(path) as image:
        width, height = image.size
        return {
            "path": str(path.resolve()),
            "filename": path.name,
            "width": width,
            "height": height,
            "pixels": width * height,
            "format": image.format,
            "mode": image.mode,
            "icc_profile": bool(image.info.get("icc_profile")),
            "size_bytes": size_bytes,
            "exif": exif_summary(image),
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="Image file, ZIP file, or directory")
    parser.add_argument("--extract-dir", type=Path, default=Path("extracted_images"))
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    source = args.input.expanduser().resolve()
    if not source.exists():
        parser.error(f"Input does not exist: {source}")

    if source.is_dir():
        candidates = [p for p in source.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED]
    elif source.suffix.lower() == ".zip":
        candidates = safe_extract_images(source, args.extract_dir.expanduser().resolve())
    elif source.suffix.lower() in SUPPORTED:
        candidates = [source]
    else:
        parser.error("Input must be a supported image, ZIP, or directory")

    records: list[dict[str, object]] = []
    unreadable: list[dict[str, str]] = []
    for path in candidates:
        try:
            records.append(inspect(path))
        except Exception as exc:  # Pillow plug-ins vary by environment.
            unreadable.append({"path": str(path), "error": str(exc)})

    records.sort(key=lambda item: (int(item["pixels"]), int(item["size_bytes"])), reverse=True)
    payload = {
        "selected": records[0] if records else None,
        "images": records,
        "unreadable": unreadable,
    }
    rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    return 0 if records else 2


if __name__ == "__main__":
    sys.exit(main())
