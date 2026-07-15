#!/usr/bin/env python3
"""Composite an already aligned patch with a supplied grayscale mask."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def load_l(path: Path) -> Image.Image:
    return Image.open(path).convert("L")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--patch", type=Path, required=True)
    parser.add_argument("--mask", type=Path, required=True, help="Final grayscale alpha mask")
    parser.add_argument("--subject-mask", type=Path, help="Full-opacity target area, required for head patches")
    parser.add_argument("--x", type=int, required=True)
    parser.add_argument("--y", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--quality", type=int, default=99)
    parser.add_argument("--min-subject-alpha", type=int, default=250)
    args = parser.parse_args()

    if not 1 <= args.quality <= 100:
        parser.error("--quality must be between 1 and 100")

    base_source = Image.open(args.base)
    exif = base_source.getexif()
    icc = base_source.info.get("icc_profile")
    base = base_source.convert("RGB")
    patch = Image.open(args.patch).convert("RGB")
    mask = load_l(args.mask)

    if patch.size != mask.size:
        parser.error(f"Patch {patch.size} and mask {mask.size} must match; align them before compositing")

    width, height = patch.size
    if args.x < 0 or args.y < 0 or args.x + width > base.width or args.y + height > base.height:
        parser.error("Patch placement lies outside the base image")

    alpha = np.asarray(mask, dtype=np.uint8)
    if args.subject_mask:
        subject_image = load_l(args.subject_mask)
        if subject_image.size != patch.size:
            parser.error("Subject mask must match patch size")
        subject = np.asarray(subject_image, dtype=np.uint8) >= 128
        if not subject.any():
            parser.error("Subject mask is empty")
        minimum = int(alpha[subject].min())
        if minimum < args.min_subject_alpha:
            parser.error(
                f"Composite mask alpha falls to {minimum} inside the subject; "
                f"required >= {args.min_subject_alpha}. Move feathering outside the subject."
            )

    base_array = np.asarray(base, dtype=np.float32).copy()
    patch_array = np.asarray(patch, dtype=np.float32)
    region = base_array[args.y : args.y + height, args.x : args.x + width]
    a = alpha.astype(np.float32)[..., None] / 255.0
    base_array[args.y : args.y + height, args.x : args.x + width] = region * (1.0 - a) + patch_array * a

    output = Image.fromarray(np.clip(base_array, 0, 255).astype(np.uint8), "RGB")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    suffix = args.out.suffix.lower()
    if suffix in {".jpg", ".jpeg"}:
        output.save(args.out, "JPEG", quality=args.quality, subsampling=0, exif=exif, icc_profile=icc)
    elif suffix == ".png":
        output.save(args.out, "PNG", icc_profile=icc)
    else:
        parser.error("Output must be JPG, JPEG, or PNG")

    print(f"Saved {args.out.resolve()} at {output.width}x{output.height}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
