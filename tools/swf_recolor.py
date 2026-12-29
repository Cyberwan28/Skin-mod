#!/usr/bin/env python3
"""Recolor SWF vector styles without changing shape geometry.

The Brawlhalla files in this repository are compressed SWFs.  This module
edits only the RGB bytes in DefineShape/2/3/4 fill and line styles.  It does
not export or rebuild the contours, matrices, sprite timelines or actions.

It is intentionally standard-library only.  The parser mirrors the shape
reader in export_swf_shapes_svg.py, including NewStyles blocks.

Examples:
    python3 tools/swf_recolor.py in.swf out.swf gold 477 478 479
    python3 tools/swf_recolor.py in.swf out.swf black 538 539 540
"""

from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib
from dataclasses import dataclass
from typing import Iterable, Sequence

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R


@dataclass(frozen=True)
class ColorRef:
    """A color's absolute byte offset in an uncompressed SWF body."""

    offset: int
    rgba: bytes


def _shape_number(tag_type: int) -> int:
    return {2: 1, 22: 2, 32: 3, 83: 4}[tag_type]


def shape_color_refs(body: bytes, tag: dict) -> tuple[int, list[ColorRef]]:
    """Return (character id, color references) for one shape tag.

    Color records are byte-aligned in SWF, so their absolute offsets can be
    patched without re-encoding any bit-packed edge record.
    """

    shape_num = _shape_number(tag["type"])
    use_alpha = shape_num >= 3
    br = R.BitReader(body, tag["pos"])
    cid = br.u16()
    R.read_rect(br)  # ShapeBounds
    if shape_num == 4:
        # DefineShape4 adds EdgeBounds and a byte of winding/stroke flags
        # before ShapeWithStyle.  They are not color records.
        R.read_rect(br)  # EdgeBounds
        br.u8()          # reserved/winding/non-scaling/scaling flags
    refs: list[ColorRef] = []

    def read_color() -> bytes:
        br.align()
        offset = br.pos
        size = 4 if use_alpha else 3
        color = br.bytes(size)
        refs.append(ColorRef(offset, color))
        return color

    def read_fill() -> None:
        fill_type = br.u8()
        if fill_type == 0x00:
            read_color()
        elif fill_type in (0x10, 0x12, 0x13):
            R._read_matrix_dec(br)
            br.read(2)  # spread
            br.read(2)  # interpolation
            stops = br.read(4)
            for _ in range(stops):
                br.u8()  # ratio
                read_color()
            if fill_type == 0x13:
                br.u16()  # FIXED8 focal point (signed 16-bit value)
        elif fill_type in (0x40, 0x41, 0x42, 0x43):
            br.u16()  # bitmap character id
            R._read_matrix_dec(br)
        else:
            raise ValueError(f"unsupported fill type {fill_type:#x} in shape {cid}")

    def read_fills() -> None:
        count = br.u8()
        if shape_num > 1 and count == 0xFF:
            count = br.u16()
        for _ in range(count):
            read_fill()

    def read_lines() -> None:
        count = br.u8()
        if count == 0xFF:
            count = br.u16()
        for _ in range(count):
            br.u16()  # line width
            if shape_num != 4:
                read_color()
                continue

            # LINESTYLE2: two bytes of bit-packed cap/join/scaling flags.
            br.read(2)       # StartCapStyle
            join_style = br.read(2)
            has_fill = br.read(1)
            br.read(1)       # NoHScaleFlag
            br.read(1)       # NoVScaleFlag
            br.read(1)       # PixelHintingFlag
            br.read(5)       # reserved
            br.read(1)       # NoClose
            br.read(2)       # EndCapStyle
            if join_style == 2:
                br.u16()     # MiterLimitFactor
            if has_fill:
                read_fill()  # gradient or bitmap stroke
            else:
                read_color()

    read_fills()
    read_lines()
    fill_bits = br.read(4)
    line_bits = br.read(4)

    # Shape records.  Only style changes can introduce another style array;
    # edge records are skipped bit-for-bit.
    while True:
        if br.read(1):
            straight = br.read(1)
            bits = br.read(4) + 2
            if straight:
                general = br.read(1)
                if general:
                    br.sread(bits)
                    br.sread(bits)
                else:
                    br.read(1)  # vertical flag
                    br.sread(bits)
            else:
                for _ in range(4):
                    br.sread(bits)
            continue

        new_styles = br.read(1)
        line_style = br.read(1)
        fill_style1 = br.read(1)
        fill_style0 = br.read(1)
        move_to = br.read(1)
        if not any((new_styles, line_style, fill_style1, fill_style0, move_to)):
            break
        if move_to:
            move_bits = br.read(5)
            br.sread(move_bits)
            br.sread(move_bits)
        if fill_style0:
            br.read(fill_bits)
        if fill_style1:
            br.read(fill_bits)
        if line_style:
            br.read(line_bits)
        if new_styles:
            read_fills()
            read_lines()
            fill_bits = br.read(4)
            line_bits = br.read(4)

    return cid, refs


def _luminance(color: bytes) -> float:
    return 0.2126 * color[0] + 0.7152 * color[1] + 0.0722 * color[2]


def _mix(a: Sequence[int], b: Sequence[int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))  # type: ignore[return-value]


def gold_color(color: bytes) -> bytes:
    """Map a source color to a gold ramp, preserving its alpha byte."""

    # Dark bronze -> saturated gold -> pale gold.  No white is introduced,
    # which is important for the dodge/double-jump effects.
    dark = (0x65, 0x30, 0x0B)
    mid = (0xD9, 0xAB, 0x25)
    bright = (0xF7, 0xC8, 0x2D)
    pale = (0xF5, 0xE6, 0x89)
    value = _luminance(color) / 255.0
    if value < 0.42:
        rgb = _mix(dark, mid, value / 0.42)
    elif value < 0.76:
        rgb = _mix(mid, bright, (value - 0.42) / 0.34)
    else:
        rgb = _mix(bright, pale, (value - 0.76) / 0.24)
    alpha = color[3:] if len(color) == 4 else b""
    return bytes(rgb) + alpha


def black_color(color: bytes, mode: str = "black") -> bytes:
    """Map a source color to a charcoal/black ramp, preserving alpha.

    Bright source colors become dark gray highlights rather than disappearing
    completely; dark source colors stay black.  ``black_hit`` uses a slightly
    lighter ramp so impact silhouettes remain readable against the arena.
    """

    value = _luminance(color) / 255.0
    ceiling = 58 if mode == "black_hit" else 48
    # A gamma curve keeps most large fills near black while retaining a few
    # lighter edge/highlight pixels.
    shade = round((value ** 1.65) * ceiling)
    alpha = color[3:] if len(color) == 4 else b""
    return bytes((shade, shade, shade)) + alpha


def recolor_body(body: bytes, info: dict, shape_ids: Iterable[int], mode: str) -> tuple[bytes, dict[int, int]]:
    """Return a new uncompressed body and the number of patched colors per shape."""

    wanted = set(shape_ids)
    missing = wanted - set(info["shapes"])
    if missing:
        raise ValueError(f"shape ids absent from SWF: {sorted(missing)}")
    mutable = bytearray(body)
    counts: dict[int, int] = {}
    for cid in sorted(wanted):
        tag = info["shapes"][cid]["tag"]
        actual_cid, refs = shape_color_refs(body, tag)
        if actual_cid != cid:
            raise ValueError(f"shape id mismatch: {actual_cid} != {cid}")
        changed = 0
        for ref in refs:
            old = ref.rgba
            new = gold_color(old) if mode == "gold" else black_color(old, mode)
            if new != old:
                mutable[ref.offset:ref.offset + len(new)] = new
                changed += 1
        counts[cid] = changed
    return bytes(mutable), counts


def encode_tag(tag_type: int, content: bytes) -> bytes:
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def write_recolored_swf(input_path: str, output_path: str, shape_ids: Iterable[int], mode: str) -> dict[int, int]:
    """Recolor selected shapes and write a CWS/FWS file with the same tags."""

    info = R.parse_swf(input_path)
    body, counts = recolor_body(info["body"], info, shape_ids, mode)
    # recolor_body returns the complete body; replace only the payloads of the
    # selected shape tags, copying every other tag byte-for-byte.
    selected = set(shape_ids)
    replacements: dict[int, bytes] = {}
    for cid in selected:
        tag = info["shapes"][cid]["tag"]
        replacements[cid] = body[tag["pos"]:tag["pos"] + tag["len"]]

    out = bytearray(body[:info["header_len"]])
    for tag in info["tags"]:
        if tag["type"] in (2, 22, 32, 83):
            br = R.BitReader(body, tag["pos"])
            cid = br.u16()
            if cid in replacements:
                out += encode_tag(tag["type"], replacements[cid])
                continue
        out += tag["raw"]

    if info["sig"] == b"CWS":
        header = b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out))
        payload = zlib.compress(bytes(out), 9)
    elif info["sig"] == b"FWS":
        header = b"FWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out))
        payload = bytes(out)
    else:
        raise ValueError(f"unsupported SWF signature {info['sig']!r}")
    parent = os.path.dirname(os.path.abspath(output_path))
    os.makedirs(parent, exist_ok=True)
    with open(output_path, "wb") as handle:
        handle.write(header + payload)

    # Read back the result and verify that every selected shape still parses.
    check = R.parse_swf(output_path)
    if len(check["tags"]) != len(info["tags"]):
        raise RuntimeError("tag count changed while writing SWF")
    for cid in selected:
        shape_color_refs(check["body"], check["shapes"][cid]["tag"])
    return counts


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("mode", choices=("gold", "black", "black_hit"))
    parser.add_argument("shapes", nargs="+", type=lambda x: int(x, 0))
    args = parser.parse_args(argv)
    counts = write_recolored_swf(args.input, args.output, args.shapes, args.mode)
    print(f"Wrote {args.output}: {len(counts)} shapes, {sum(counts.values())} colors patched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
