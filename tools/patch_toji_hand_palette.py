#!/usr/bin/env python3
"""Build the Toji hand-palette diagnostic without re-encoding shape geometry.

The input is the published BASE_HANDS_MOUTH diagnostic.  Only RGB bytes in the
36 TechNinja hand/glove shape style tables are changed.  Sprite timelines,
place-object references, contours, bounds, the restored forearms and the mouth
are copied unchanged.  Other characters' hand variants are not included.

This is a visual diagnostic, not an in-game validation.  The result must not be
installed as a finished Toji skin.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import fix_toji_candidate_character_ids as F
import swf_recolor as S

INPUT_SHA256 = "01cdcce1f35526042ed6cab029a0293ea219019384f3a320fff6418e23ab20d1"
DEFAULT_INPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_BASE_HANDS_MOUTH.swf"
DEFAULT_OUTPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_HAND_PALETTE.swf"
DEFAULT_REPORT = ROOT / "review_toji_visual" / "toji_session_candidate_hand_palette.json"

# TechNinja hand/glove shapes only.  ScubaGear, Synth and NutCrackNinja
# variants deliberately remain outside this diagnostic.
SHAPE_IDS = (
    1208, 1240, 1272, 1304, 1336, 1368, 1400, 1432, 1464, 1496,
    1528, 1560, 1592, 1624, 1656, 1688, 1720, 1752, 1784, 1816,
    1848, 1880, 1922, 1962, 2028, 2060, 2092, 2124, 2156, 2188,
    2220, 2252, 2284, 2316, 2348, 2380,
)
EXPECTED_COLOR_REFS = 380
EXPECTED_PATCHES = 314

# Existing TechNinja gray/blue styles -> the lighter/darker Toji test palette.
# Alpha bytes, black outlines and every non-matching color are preserved.
COLOR_MAP = {
    (0x88, 0x9C, 0x9F): (0xF8, 0xC3, 0x94),  # main skin
    (0x68, 0x7E, 0x82): (0xA2, 0x79, 0x74),  # skin shadow
    (0xD0, 0xDD, 0xDB): (0xEE, 0xD0, 0xB8),  # light skin
    (0xFE, 0xFE, 0xFE): (0xEE, 0xD0, 0xB8),  # highlight -> skin
    (0xCC, 0xCC, 0xCC): (0xA2, 0x79, 0x74),  # secondary shade
    (0x15, 0x1F, 0x40): (0x26, 0x28, 0x2F),  # dark blue -> wrap
    (0x3D, 0x47, 0x72): (0x26, 0x28, 0x2F),  # dark blue -> wrap
    (0x36, 0xF4, 0xFE): (0x26, 0x28, 0x2F),  # cyan disk -> dark plate
    (0xB3, 0xFB, 0xFF): (0xA2, 0x79, 0x74),  # cyan highlight -> shadow
    (0x72, 0x73, 0x6C): (0x26, 0x28, 0x2F),
    (0x44, 0x58, 0x61): (0x26, 0x28, 0x2F),
    (0x85, 0x88, 0x8F): (0xA2, 0x79, 0x74),
    (0x99, 0x99, 0x99): (0xA2, 0x79, 0x74),
    (0xE6, 0xE6, 0xE6): (0xEE, 0xD0, 0xB8),
    (0x00, 0xFF, 0x00): (0x26, 0x28, 0x2F),
    (0xFF, 0xFF, 0xFF): (0xEE, 0xD0, 0xB8),
    (0x0F, 0x0F, 0x11): (0x26, 0x28, 0x2F),
    (0xFF, 0x00, 0x00): (0xA2, 0x79, 0x74),
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rgb_hex(value: bytes | tuple[int, int, int]) -> str:
    return "#" + "".join(f"{channel:02x}" for channel in value[:3])


def write_swf(info: dict, body: bytes, output: Path) -> None:
    header = info["sig"] + bytes([info["ver"]]) + struct.pack("<I", 8 + len(body))
    if info["sig"] == b"CWS":
        data = header + zlib.compress(body, 9)
    elif info["sig"] == b"FWS":
        data = header + body
    else:
        raise ValueError(f"unsupported SWF signature {info['sig']!r}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data)


def validate_character_references(info: dict) -> list[int]:
    """Scan every display-list reference in this candidate's SWF layout."""
    ids = {cid for _kind, cid in F.definitions(info)}
    missing: list[int] = []

    def scan(start: int, end: int) -> None:
        for rec in F.iter_records(info["body"], start, end):
            if rec["type"] in F.PLACE_TYPES:
                payload = info["body"][rec["pos"]:rec["pos"] + rec["len"]]
                cid = F.place_cid(payload, rec["type"])
                if cid not in ids:
                    missing.append(cid)
            if rec["type"] == 39:
                scan(rec["pos"] + 4, rec["pos"] + rec["len"])

    scan(info["header_len"], len(info["body"]))
    return sorted(set(missing))


def build(input_path: Path, output_path: Path) -> dict:
    if sha256(input_path) != INPUT_SHA256:
        raise ValueError(
            "input is not the published BASE_HANDS_MOUTH diagnostic; "
            f"expected SHA-256 {INPUT_SHA256}"
        )
    info = R.parse_swf(str(input_path))
    selected = set(SHAPE_IDS)
    missing_shapes = selected - set(info["shapes"])
    if missing_shapes:
        raise ValueError(f"missing target shapes: {sorted(missing_shapes)}")

    body = bytearray(info["body"])
    changes: list[dict] = []
    color_offsets: dict[int, set[int]] = {cid: set() for cid in SHAPE_IDS}
    seen_offsets: set[int] = set()
    for cid in SHAPE_IDS:
        tag = info["shapes"][cid]["tag"]
        actual_cid, refs = S.shape_color_refs(info["body"], tag)
        if actual_cid != cid:
            raise ValueError(f"shape ID mismatch for {cid}: {actual_cid}")
        for ref in refs:
            if ref.offset in seen_offsets:
                raise ValueError(f"duplicate color offset {ref.offset}")
            seen_offsets.add(ref.offset)
            color_offsets[cid].add(ref.offset)
            old = ref.rgba[:3]
            new = COLOR_MAP.get(tuple(old))
            if new is None or bytes(new) == old:
                continue
            replacement = bytes(new) + ref.rgba[3:]
            if len(replacement) != len(ref.rgba):
                raise AssertionError("color width changed")
            body[ref.offset:ref.offset + len(replacement)] = replacement
            changes.append({
                "shape_id": cid,
                "body_offset": ref.offset,
                "old": rgb_hex(old),
                "new": rgb_hex(new),
            })

    if len(seen_offsets) != EXPECTED_COLOR_REFS:
        raise AssertionError(f"unexpected color-reference count: {len(seen_offsets)}")
    if len(changes) != EXPECTED_PATCHES:
        raise AssertionError(f"unexpected patch count: {len(changes)}")

    # Rebuild only the container.  All shape payloads have exactly the same
    # length; only the RGB bytes listed above differ.
    out = bytearray(body[:info["header_len"]])
    changed_tag_offsets: list[int] = []
    for tag in info["tags"]:
        raw = body[tag["off"]:tag["off"] + len(tag["raw"])]
        if tag["type"] in F.SHAPE_TYPES:
            cid = F.definition_id(info, tag)
            if cid in selected:
                raw = S.encode_tag(tag["type"], raw[tag["pos"] - tag["off"]:])
                changed_tag_offsets.append(tag["off"])
        out += raw
    last = info["tags"][-1]
    out += body[last["off"] + len(last["raw"]):]
    if len(out) != len(info["body"]):
        raise AssertionError("uncompressed SWF body length changed")
    write_swf(info, bytes(out), output_path)

    # Read back the actual artifact and verify structure and byte scope.
    check = R.parse_swf(str(output_path))
    if len(check["tags"]) != len(info["tags"]):
        raise AssertionError("tag count changed")
    if len(check["shapes"]) != len(info["shapes"]):
        raise AssertionError("shape count changed")
    for before, after in zip(info["tags"], check["tags"]):
        if before["off"] not in changed_tag_offsets and before["raw"] != after["raw"]:
            raise AssertionError(f"unexpected tag change at {before['off']}")
        if before["type"] == 39 and before["raw"] != after["raw"]:
            raise AssertionError(f"sprite changed at {before['off']}")
    if changed_tag_offsets != sorted(changed_tag_offsets):
        raise AssertionError("changed tag offsets are not ordered")

    for cid in SHAPE_IDS:
        old_tag = info["shapes"][cid]["tag"]
        new_tag = check["shapes"][cid]["tag"]
        if old_tag["type"] != new_tag["type"] or old_tag["len"] != new_tag["len"]:
            raise AssertionError(f"shape layout changed for {cid}")
        old_payload = info["body"][old_tag["pos"]:old_tag["pos"] + old_tag["len"]]
        new_payload = check["body"][new_tag["pos"]:new_tag["pos"] + new_tag["len"]]
        # Absolute body offsets are unchanged because payload lengths are fixed.
        relative_offsets = {offset - old_tag["pos"] for offset in color_offsets[cid]}
        color_width = 4 if old_tag["type"] in (32, 83) else 3
        relative_color_bytes = {
            index
            for start in relative_offsets
            for index in range(start, start + color_width)
        }
        for index, (old_byte, new_byte) in enumerate(zip(old_payload, new_payload)):
            if index not in relative_color_bytes and old_byte != new_byte:
                raise AssertionError(f"non-color byte changed in shape {cid} at {index}")
        S.shape_color_refs(check["body"], new_tag)
        E.decode_shape(check["body"], new_tag["pos"], new_tag["type"])

    counts = collections.Counter(cid for _kind, cid in F.definitions(check))
    duplicates = {cid: count for cid, count in counts.items() if count > 1}
    if duplicates:
        raise AssertionError(f"duplicate definition IDs: {duplicates}")
    missing_references = validate_character_references(check)
    if missing_references:
        raise AssertionError(f"missing character references: {missing_references}")

    # Explicitly protect the previously published mouth and restored forearms.
    if info["shapes"][2528]["tag"]["raw"] != check["shapes"][2528]["tag"]["raw"]:
        raise AssertionError("mouth shape changed")
    input_sprites = {
        F.definition_id(info, tag): tag["raw"]
        for tag in info["tags"] if tag["type"] == 39
    }
    check_sprites = {
        F.definition_id(check, tag): tag["raw"]
        for tag in check["tags"] if tag["type"] == 39
    }
    for sid in (178, 210, 242, 274):
        if input_sprites[sid] != check_sprites[sid]:
            raise AssertionError(f"restored forearm sprite {sid} changed")

    report = {
        "status": "CANDIDATE_DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL",
        "input": str(input_path),
        "input_sha256": sha256(input_path),
        "output": str(output_path),
        "output_sha256": sha256(output_path),
        "output_bytes": output_path.stat().st_size,
        "construction": "RGB-only palette patch to 36 TechNinja hand/glove shapes",
        "shape_ids": list(SHAPE_IDS),
        "color_references": len(seen_offsets),
        "color_patches": len(changes),
        "color_map": {rgb_hex(old): rgb_hex(new) for old, new in COLOR_MAP.items()},
        "changed_tags": changed_tag_offsets,
        "other_tags_copied_raw": True,
        "all_sprite_tags_unchanged": True,
        "restored_forearm_sprite_ids_unchanged": [178, 210, 242, 274],
        "mouth_shape_2528_unchanged": True,
        "geometry_and_non_color_bytes_unchanged": True,
        "decoded_target_shapes": len(SHAPE_IDS),
        "tags": len(check["tags"]),
        "shapes": len(check["shapes"]),
        "duplicate_definition_ids": duplicates,
        "missing_character_references": missing_references,
        "in_game_rig_validated": False,
        "in_game_crash_validated": False,
        "visual_scope": "Recolor of existing geometry; retains the mechanical disk/emblem and is not exact reference artwork.",
        "changes": changes,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    report = build(args.input, args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    summary = {key: value for key, value in report.items() if key != "changes"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
