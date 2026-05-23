#!/usr/bin/env python3
"""Convert Super Jordi ACG images to 8-bit paletted PCX files.

ACG layout, inferred from the bundled game assets:
  bytes 0..4    asset identifier
  bytes 5..6    width, little-endian
  bytes 7..8    height, little-endian
  bytes 9..776  256-color RGB palette, 3 bytes per entry
  bytes 777..   PCX-style RLE pixel indices

Some ACG files also keep a duplicate PCX palette trailer after the image data.
The converter stops after width * height decoded pixels and ignores that trailer.
"""

from __future__ import annotations

import argparse
import struct
from pathlib import Path


ACG_HEADER_SIZE = 9
PALETTE_SIZE = 256 * 3
ACG_DATA_OFFSET = ACG_HEADER_SIZE + PALETTE_SIZE


class AcgError(ValueError):
    pass


def decode_acg(path: Path) -> tuple[int, int, bytes, bytes]:
    raw = path.read_bytes()
    if len(raw) < ACG_DATA_OFFSET:
        raise AcgError(f"{path}: file is too small to contain an ACG header")

    width = int.from_bytes(raw[5:7], "little")
    height = int.from_bytes(raw[7:9], "little")
    if width <= 0 or height <= 0:
        raise AcgError(f"{path}: invalid dimensions {width}x{height}")

    palette = raw[ACG_HEADER_SIZE:ACG_DATA_OFFSET]
    encoded = raw[ACG_DATA_OFFSET:]
    target = width * height
    pixels = bytearray()
    pos = 0

    while len(pixels) < target:
        if pos >= len(encoded):
            raise AcgError(
                f"{path}: RLE stream ended after {len(pixels)} of {target} pixels"
            )

        code = encoded[pos]
        pos += 1
        if code >= 0xC0:
            count = code & 0x3F
            if count == 0:
                raise AcgError(f"{path}: invalid zero-length RLE run at byte {pos - 1}")
            if pos >= len(encoded):
                raise AcgError(f"{path}: missing byte value after RLE run at byte {pos - 1}")
            value = encoded[pos]
            pos += 1
            if len(pixels) + count > target:
                raise AcgError(f"{path}: RLE stream expands past expected image size")
            pixels.extend([value] * count)
        else:
            pixels.append(code)

    return width, height, palette, bytes(pixels)


def pcx_rle_encode_row(row: bytes) -> bytes:
    encoded = bytearray()
    pos = 0
    while pos < len(row):
        value = row[pos]
        run = 1
        while pos + run < len(row) and row[pos + run] == value and run < 63:
            run += 1

        if run > 1 or value >= 0xC0:
            encoded.extend((0xC0 | run, value))
        else:
            encoded.append(value)
        pos += run

    return bytes(encoded)


def build_pcx(width: int, height: int, palette: bytes, pixels: bytes) -> bytes:
    if len(palette) != PALETTE_SIZE:
        raise AcgError("palette must contain exactly 768 bytes")
    if len(pixels) != width * height:
        raise AcgError("pixel buffer does not match image dimensions")

    bytes_per_line = width + (width & 1)
    header = bytearray(128)
    header[0] = 0x0A  # ZSoft PCX
    header[1] = 5     # PC Paintbrush 3.0+, required for 256-color palette trailer
    header[2] = 1     # RLE
    header[3] = 8     # 8 bits per pixel per plane
    struct.pack_into("<HHHH", header, 4, 0, 0, width - 1, height - 1)
    struct.pack_into("<HH", header, 12, width, height)
    header[64] = 0
    header[65] = 1
    struct.pack_into("<H", header, 66, bytes_per_line)
    struct.pack_into("<H", header, 68, 1)  # color image
    struct.pack_into("<HH", header, 70, width, height)

    body = bytearray()
    for y in range(height):
        start = y * width
        row = pixels[start : start + width]
        if bytes_per_line != width:
            row += b"\x00"
        body.extend(pcx_rle_encode_row(row))

    return bytes(header) + bytes(body) + b"\x0c" + palette


def convert_one(src: Path, dst: Path) -> tuple[int, int]:
    width, height, palette, pixels = decode_acg(src)
    pcx = build_pcx(width, height, palette, pixels)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(pcx)
    return width, height


def default_inputs() -> list[Path]:
    return sorted(Path(".").glob("*.ACG")) + sorted(Path(".").glob("*.acg"))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert ACG images to PCX.")
    parser.add_argument(
        "inputs",
        nargs="*",
        type=Path,
        help="ACG files to convert. Defaults to all *.ACG/*.acg files in the current directory.",
    )
    parser.add_argument(
        "-o",
        "--output-dir",
        type=Path,
        help="Write PCX files into this directory instead of next to each source file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    inputs = args.inputs or default_inputs()
    if not inputs:
        raise SystemExit("No ACG files found.")

    for src in inputs:
        if args.output_dir is None:
            dst = src.with_suffix(".pcx")
        else:
            dst = args.output_dir / src.with_suffix(".pcx").name
        width, height = convert_one(src, dst)
        print(f"{src} -> {dst} ({width}x{height})")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
