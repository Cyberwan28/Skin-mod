#!/usr/bin/env python3
"""Apply the requested Toji mouth retouch to the BASE_HANDS diagnostic.

The input is the local SWF containing the four restored base Forearm sprites.
Only shape 2528 (sprite 932, a_Mouth_TechNinja) is rewritten.  The small dark
contour at run 1 / contour 1 is moved left by changing its initial MoveTo;
all of its original edge records are copied bit-for-bit.  A local black+gray
fill table lightens only that contour.  Every other SWF tag is copied raw.

This is a diagnostic artifact, not an in-game validation.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import fix_toji_candidate_character_ids as F

CID = 2528
# Bit positions in the original DefineShape2 payload: (byte, bit).
TARGET_STYLE_START = (242, 0)
TARGET_STYLE_END = (245, 6)
NEXT_STYLE_START = (352, 4)
NEXT_STYLE_END = (356, 2)
END_RECORD_START = (479, 6)
TARGET_MOVE = (38, -234)  # twips; decoded start = (1.9, -11.7) px
NEXT_MOVE = (-38, -241)   # twips; decoded start = (-1.9, -12.05) px


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def absolute(pos: tuple[int, int]) -> int:
    return pos[0] * 8 + pos[1]


def copy_bits(writer: R.BitWriter, source: bytes,
              start: tuple[int, int], end: tuple[int, int]) -> None:
    count = absolute(end) - absolute(start)
    if count < 0:
        raise ValueError("reversed shape bit range")
    reader = R.BitReader(source)
    reader.pos, reader.bit = start
    for _ in range(count):
        writer.write(reader.read(1), 1)


def make_payload(info: dict, gray: tuple[int, int, int],
                 dx_twips: int) -> bytes:
    tag = info["shapes"][CID]["tag"]
    payload = info["body"][tag["pos"]:tag["pos"] + tag["len"]]
    if len(payload) != 481 or payload[:2] != struct.pack("<H", CID):
        raise ValueError("unexpected mouth shape layout; refusing to guess offsets")
    _cid, _bounds, _fills, _lines, runs = E.decode_shape(
        info["body"], tag["pos"], tag["type"])
    if len(runs) != 2 or [len(r[3]) for r in runs] != [1, 3]:
        raise ValueError("unexpected mouth contour layout")
    if runs[1][3][1][0][1] != (1.9, -11.7):
        raise ValueError("target contour is not the expected small right mark")
    if runs[1][3][2][0][1] != (-1.9, -12.05):
        raise ValueError("following contour is not the expected left mark")

    writer = R.BitWriter()
    # The target StyleChange starts on a byte boundary.  Everything before
    # it, including both original style tables, remains byte-for-byte intact.
    writer.bytes.extend(payload[:TARGET_STYLE_START[0]])

    # NewStyles gets its own record with MoveTo clear.  This avoids readers
    # that flush a newly-created contour when MoveTo and NewStyles coincide.
    writer.write(0, 1)  # StyleChangeRecord
    writer.write(1, 1)  # NewStyles
    writer.write(0, 1)  # no line-style change
    writer.write(0, 1)  # no fillStyle1 change in this record
    writer.write(0, 1)  # no fillStyle0 change
    writer.write(0, 1)  # no MoveTo
    writer.align()
    # Index 1 remains black; index 2 is the new, slightly lighter gray.
    writer.bytes.extend(R.encode_fill_array([
        ("solid", (0, 0, 0, 255)),
        ("solid", tuple(gray) + (255,)),
    ], False))
    writer.bytes.append(0)  # no line styles
    writer.write(2, 4)      # NumFillBits = 2
    writer.write(0, 4)      # NumLineBits = 0

    # Start the target contour with gray.  Moving this initial point shifts
    # the complete contour while leaving every relative edge delta untouched.
    writer.write(0, 1); writer.write(0, 1); writer.write(0, 1)
    writer.write(1, 1); writer.write(0, 1); writer.write(1, 1)
    mx, my = TARGET_MOVE[0] + dx_twips, TARGET_MOVE[1]
    mb = max(R.signed_bits_needed(mx), R.signed_bits_needed(my), 1)
    writer.write(mb, 5)
    writer.write_signed(mx, mb)
    writer.write_signed(my, mb)
    writer.write(2, 2)      # gray fill index 2

    copy_bits(writer, payload, TARGET_STYLE_END, NEXT_STYLE_START)

    # The following contour returns to the original black index 1.
    writer.write(0, 1); writer.write(0, 1); writer.write(0, 1)
    writer.write(1, 1); writer.write(0, 1); writer.write(1, 1)
    mx, my = NEXT_MOVE
    mb = max(R.signed_bits_needed(mx), R.signed_bits_needed(my), 1)
    writer.write(mb, 5)
    writer.write_signed(mx, mb)
    writer.write_signed(my, mb)
    writer.write(1, 2)

    copy_bits(writer, payload, NEXT_STYLE_END, END_RECORD_START)
    writer.write(0, 6)      # EndShapeRecord
    return bytes(writer.to_bytes())


def write_variant(input_path: Path, output_path: Path,
                  gray: tuple[int, int, int], dx_twips: int) -> dict:
    info = R.parse_swf(str(input_path))
    tag = info["shapes"][CID]["tag"]
    payload = make_payload(info, gray, dx_twips)
    body = bytearray(info["body"][:info["header_len"]])
    for item in info["tags"]:
        body += (F.encode_tag(item["type"], payload)
                 if item["off"] == tag["off"] else item["raw"])
    F.write_swf(info, bytes(body), output_path)

    check = R.parse_swf(str(output_path))
    if len(check["tags"]) != len(info["tags"]):
        raise AssertionError("tag count changed")
    changed = [x["off"] for x, y in zip(info["tags"], check["tags"])
               if x["raw"] != y["raw"]]
    if changed != [tag["off"]]:
        raise AssertionError(f"unexpected changed tags: {changed}")
    check_tag = check["shapes"][CID]["tag"]
    E.decode_shape(check["body"], check_tag["pos"], check_tag["type"])
    counts = collections.Counter(cid for _kind, cid in F.definitions(check))
    duplicates = {cid: n for cid, n in counts.items() if n > 1}
    if duplicates:
        raise AssertionError(f"duplicate definition IDs: {duplicates}")
    return {
        "status": "DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL",
        "input": str(input_path),
        "input_sha256": sha256(input_path),
        "output": str(output_path),
        "output_sha256": sha256(output_path),
        "output_bytes": output_path.stat().st_size,
        "shape_id": CID,
        "sprite_id": 932,
        "sprite_name": "a_Mouth_TechNinja",
        "target": "run 1, contour 1 (small dark mark at the right of the mouth)",
        "gray_rgb": list(gray),
        "shift_left_px": -dx_twips / R.TW,
        "shape_payload_bytes_before": tag["len"],
        "shape_payload_bytes_after": len(payload),
        "changed_tags": changed,
        "other_tags_copied_raw": True,
        "duplicate_definition_ids": duplicates,
        "in_game_rig_validated": False,
        "in_game_crash_validated": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--gray", type=int, nargs=3, default=(55, 55, 55),
                        metavar=("R", "G", "B"))
    parser.add_argument("--shift-left-px", type=float, default=1.0)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not all(0 <= value <= 255 for value in args.gray):
        parser.error("gray channels must be between 0 and 255")
    if args.shift_left_px < 0:
        parser.error("--shift-left-px must be non-negative")
    dx_twips = -int(round(args.shift_left_px * R.TW))
    report = write_variant(args.input, args.output, tuple(args.gray), dx_twips)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
