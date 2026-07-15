#!/usr/bin/env python3
"""Verify output dimensions, mask opacity, background preservation, and patch sharpness retention."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def rgb(path: Path) -> tuple[Image.Image, np.ndarray]:
    image = Image.open(path).convert("RGB")
    return image, np.asarray(image, dtype=np.float32)


def sharpness(gray: np.ndarray, selection: np.ndarray) -> float:
    gx = np.abs(np.diff(gray, axis=1, append=gray[:, -1:]))
    gy = np.abs(np.diff(gray, axis=0, append=gray[-1:, :]))
    energy = gx + gy
    values = energy[selection]
    return float(values.mean()) if values.size else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--patch", type=Path)
    parser.add_argument("--mask", type=Path)
    parser.add_argument("--subject-mask", type=Path)
    parser.add_argument("--x", type=int, default=0)
    parser.add_argument("--y", type=int, default=0)
    parser.add_argument("--outside-mean-limit", type=float, default=3.0)
    parser.add_argument("--sharpness-ratio-min", type=float, default=0.85)
    parser.add_argument("--json-out", type=Path)
    args = parser.parse_args()

    base_image, base = rgb(args.base)
    output_image, output = rgb(args.output)
    checks: dict[str, object] = {}
    failures: list[str] = []

    checks["base_size"] = list(base_image.size)
    checks["output_size"] = list(output_image.size)
    checks["dimensions_match"] = base_image.size == output_image.size
    if not checks["dimensions_match"]:
        failures.append("Output dimensions do not match the base image")

    if base_image.size == output_image.size and args.mask:
        mask_image = Image.open(args.mask).convert("L")
        mask = np.asarray(mask_image, dtype=np.uint8)
        h, w = mask.shape
        if args.x < 0 or args.y < 0 or args.x + w > base_image.width or args.y + h > base_image.height:
            failures.append("Mask placement lies outside the image")
        else:
            full_mask = np.zeros((base_image.height, base_image.width), dtype=np.uint8)
            full_mask[args.y : args.y + h, args.x : args.x + w] = mask
            outside = full_mask <= 5
            difference = np.abs(output - base).mean(axis=2)
            outside_mean = float(difference[outside].mean()) if outside.any() else 0.0
            outside_p99 = float(np.quantile(difference[outside], 0.99)) if outside.any() else 0.0
            checks["outside_change_mean"] = outside_mean
            checks["outside_change_p99"] = outside_p99
            if outside_mean > args.outside_mean_limit:
                failures.append("Pixels outside the composite mask changed too much")

    if args.subject_mask and args.mask:
        subject = np.asarray(Image.open(args.subject_mask).convert("L"), dtype=np.uint8) >= 128
        mask = np.asarray(Image.open(args.mask).convert("L"), dtype=np.uint8)
        if subject.shape != mask.shape:
            failures.append("Subject mask and composite mask sizes differ")
        elif subject.any():
            minimum = int(mask[subject].min())
            checks["minimum_subject_alpha"] = minimum
            if minimum < 250:
                failures.append("Composite mask is translucent inside the subject")

    if args.patch and args.subject_mask and base_image.size == output_image.size:
        patch_image, patch = rgb(args.patch)
        subject = np.asarray(Image.open(args.subject_mask).convert("L"), dtype=np.uint8) >= 128
        if patch_image.size != (subject.shape[1], subject.shape[0]):
            failures.append("Patch and subject mask sizes differ")
        elif args.x + patch_image.width <= output_image.width and args.y + patch_image.height <= output_image.height:
            out_region = output[args.y : args.y + patch_image.height, args.x : args.x + patch_image.width]
            patch_gray = patch.mean(axis=2)
            output_gray = out_region.mean(axis=2)
            patch_score = sharpness(patch_gray, subject)
            output_score = sharpness(output_gray, subject)
            ratio = output_score / patch_score if patch_score > 0 else 1.0
            checks["patch_sharpness"] = patch_score
            checks["output_sharpness"] = output_score
            checks["sharpness_ratio"] = ratio
            if ratio < args.sharpness_ratio_min:
                failures.append("Output is materially softer than the standalone patch")

    checks["passed"] = not failures
    checks["failures"] = failures
    rendered = json.dumps(checks, ensure_ascii=False, indent=2)
    print(rendered)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(rendered + "\n", encoding="utf-8")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
