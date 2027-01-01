#!/usr/bin/env python3
"""Make TechNinja hands skin-toned and mask their gray forearm shapes.

Input is the previously published HAND_PALETTE diagnostic.  The 33 remaining
hand shapes keep their geometry and black outlines, while dark wrap/disk
colors become skin shadow.  Seven gray forearm shapes are masked by replacing
their PlaceObject character IDs with newly-created empty shapes of identical
bounds.  Original shape definitions and sprite timelines remain present.

This is a diagnostic artifact, not an in-game validation.  Do not install it
as a finished Toji skin.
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

INPUT_SHA256 = "2169178a4d8258ce966e1fd0655a2f0632496cfc741b1d864f4d603afeadf6c0"
DEFAULT_INPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_HAND_PALETTE.swf"
DEFAULT_OUTPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_SKIN_NO_GRAY_FOREARMS.swf"
DEFAULT_REPORT = ROOT / "review_toji_visual" / "toji_session_candidate_skin_no_gray_forearms.json"

# The three WeaponFistsForearm shapes and the four restored a_Forearm shapes.
FOREARM_SHAPE_IDS = (177, 209, 241, 273, 1880, 1922, 1962)
ALL_HAND_PALETTE_SHAPE_IDS = (
    1208, 1240, 1272, 1304, 1336, 1368, 1400, 1432, 1464, 1496,
    1528, 1560, 1592, 1624, 1656, 1688, 1720, 1752, 1784, 1816,
    1848, 1880, 1922, 1962, 2028, 2060, 2092, 2124, 2156, 2188,
    2220, 2252, 2284, 2316, 2348, 2380,
)
HAND_SHAPE_IDS = tuple(cid for cid in ALL_HAND_PALETTE_SHAPE_IDS if cid not in FOREARM_SHAPE_IDS)

BLACK = (0x00, 0x00, 0x00)
DARK_WRAP_OR_DISK = (0x26, 0x28, 0x2F)
SKIN_MAIN = (0xF8, 0xC3, 0x94)
SKIN_SHADOW = (0xA2, 0x79, 0x74)
SKIN_LIGHT = (0xEE, 0xD0, 0xB8)
SKIN_COLORS = {SKIN_MAIN, SKIN_SHADOW, SKIN_LIGHT}
EXPECTED_HAND_COLOR_REFS = 354
EXPECTED_SKIN_PATCHES = 69
EXPECTED_HIDDEN_REFERENCES = 8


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


def make_blank_payload(info: dict, old_cid: int, new_cid: int) -> bytes:
    """Make an empty DefineShape with the old shape's bounds and no fills."""
    tag = info["shapes"][old_cid]["tag"]
    if tag["type"] != 2:
        raise ValueError(f"expected DefineShape for mask source {old_cid}, got {tag['type']}")
    payload = info["body"][tag["pos"]:tag["pos"] + tag["len"]]
    br = R.BitReader(payload)
    br.u16()
    R.read_rect(br)
    # Keep the original CID-independent bounds bytes, replacing only the CID.
    prefix = payload[:br.pos]
    records = R.BitWriter()
    records.write(1, 4)  # NumFillBits; no fill records follow.
    records.write(1, 4)  # NumLineBits; no line records follow.
    records.write(0, 6)  # EndShapeRecord
    return struct.pack("<H", new_cid) + prefix[2:] + b"\0\0" + records.to_bytes()


def rewrite_sprite(info: dict, target: dict, cid_map: dict[int, int]) -> tuple[bytes, int]:
    """Rewrite only matching character IDs in one sprite's PlaceObjects."""
    body = info["body"]
    content = body[target["pos"]:target["pos"] + target["len"]]
    out = bytearray(content[:4])
    changed = 0
    for rec in F.iter_records(body, target["pos"] + 4, target["pos"] + target["len"]):
        if rec["type"] == 0:
            out += F.encode_tag(0, b"")
            break
        payload = bytearray(body[rec["pos"]:rec["pos"] + rec["len"]])
        modified = False
        if rec["type"] in F.PLACE_TYPES:
            cid = F.place_cid(payload, rec["type"])
            if cid in cid_map:
                F.set_place_cid(payload, rec["type"], cid_map[cid])
                changed += 1
                modified = True
        out += F.encode_tag(rec["type"], bytes(payload)) if modified else rec["raw"]
    else:
        raise ValueError(f"sprite {F.definition_id(info, target)} has no End tag")
    return F.encode_tag(39, bytes(out)), changed


def build(input_path: Path, output_path: Path) -> dict:
    if sha256(input_path) != INPUT_SHA256:
        raise ValueError(f"input must be HAND_PALETTE SHA-256 {INPUT_SHA256}")
    info = R.parse_swf(str(input_path))
    body = info["body"]
    selected_hands = set(HAND_SHAPE_IDS)
    hidden = set(FOREARM_SHAPE_IDS)
    if selected_hands & hidden or not selected_hands <= set(info["shapes"]):
        raise ValueError("invalid hand/forearm shape selection")
    if not hidden <= set(info["shapes"]):
        raise ValueError("one or more forearm source shapes are missing")

    # Allocate fresh definition IDs for empty masks; never reuse a sprite ID.
    next_id = max(cid for _kind, cid in F.definitions(info)) + 1
    blank_map: dict[int, int] = {}
    blank_payloads: dict[int, bytes] = {}
    for old_cid in FOREARM_SHAPE_IDS:
        if next_id in {cid for _kind, cid in F.definitions(info)}:
            raise ValueError(f"blank shape ID collision at {next_id}")
        blank_map[old_cid] = next_id
        blank_payloads[old_cid] = make_blank_payload(info, old_cid, next_id)
        next_id += 1

    # Find every reference before changing anything.  This candidate uses
    # PlaceObject2 flags 3/6, which F.find_references handles explicitly.
    hidden_references: list[dict] = []
    for old_cid in FOREARM_SHAPE_IDS:
        for parent, rec in F.find_references(info, old_cid):
            if parent is None:
                raise ValueError(f"root reference to forearm shape {old_cid} needs separate handling")
            hidden_references.append({"shape_id": old_cid, "sprite_id": parent, "tag_offset": rec["off"]})
    if len(hidden_references) != EXPECTED_HIDDEN_REFERENCES:
        raise AssertionError(f"unexpected hidden reference count: {len(hidden_references)}")

    refs_by_sprite: dict[int, dict[int, int]] = collections.defaultdict(dict)
    for item in hidden_references:
        refs_by_sprite[item["sprite_id"]][item["shape_id"]] = blank_map[item["shape_id"]]

    sprite_replacements: dict[int, bytes] = {}
    hidden_sprite_ids: list[int] = []
    for tag in info["tags"]:
        if tag["type"] != 39:
            continue
        sid = F.definition_id(info, tag)
        if sid not in refs_by_sprite:
            continue
        replacement, changed = rewrite_sprite(info, tag, refs_by_sprite[sid])
        expected = sum(1 for item in hidden_references if item["sprite_id"] == sid)
        if changed != expected:
            raise AssertionError(f"sprite {sid}: changed {changed}, expected {expected}")
        sprite_replacements[sid] = replacement
        hidden_sprite_ids.append(sid)
    if len(sprite_replacements) != len(refs_by_sprite):
        raise AssertionError("not every referencing sprite was rewritten")

    # Recolor only the 33 actual hand shapes.  The input palette is already
    # known; refusing an unknown color prevents accidental recoloring elsewhere.
    mutable = bytearray(body)
    skin_changes: list[dict] = []
    hand_color_refs = 0
    for cid in HAND_SHAPE_IDS:
        tag = info["shapes"][cid]["tag"]
        actual_cid, refs = S.shape_color_refs(body, tag)
        if actual_cid != cid:
            raise ValueError(f"shape ID mismatch for {cid}")
        hand_color_refs += len(refs)
        for ref in refs:
            old = tuple(ref.rgba[:3])
            if old == BLACK or old in SKIN_COLORS:
                continue
            if old != DARK_WRAP_OR_DISK:
                raise ValueError(f"unexpected color {rgb_hex(old)} in hand shape {cid}")
            replacement = bytes(SKIN_SHADOW) + ref.rgba[3:]
            mutable[ref.offset:ref.offset + len(replacement)] = replacement
            skin_changes.append({
                "shape_id": cid,
                "body_offset": ref.offset,
                "old": rgb_hex(old),
                "new": rgb_hex(SKIN_SHADOW),
            })
    if hand_color_refs != EXPECTED_HAND_COLOR_REFS:
        raise AssertionError(f"unexpected hand color-reference count: {hand_color_refs}")
    if len(skin_changes) != EXPECTED_SKIN_PATCHES:
        raise AssertionError(f"unexpected skin patch count: {len(skin_changes)}")

    # Assemble original tags plus seven empty definitions.  The blank tags are
    # inserted before the first sprite; all original tag payloads keep their
    # lengths except for the intended CID substitutions in eight sprites.
    out = bytearray(mutable[:info["header_len"]])
    expected_raw: list[bytes] = []
    blank_raws = [F.encode_tag(2, blank_payloads[cid]) for cid in FOREARM_SHAPE_IDS]
    inserted = False
    for tag in info["tags"]:
        if tag["type"] == 39 and not inserted:
            for raw in blank_raws:
                out += raw
                expected_raw.append(raw)
            inserted = True
        if tag["type"] == 39 and F.definition_id(info, tag) in sprite_replacements:
            raw = sprite_replacements[F.definition_id(info, tag)]
        elif tag["type"] in F.SHAPE_TYPES and F.definition_id(info, tag) in selected_hands:
            raw = F.encode_tag(tag["type"], bytes(mutable[tag["pos"]:tag["pos"] + tag["len"]]))
        else:
            raw = tag["raw"]
        out += raw
        expected_raw.append(raw)
    if not inserted:
        raise AssertionError("could not insert blank shape definitions")
    last = info["tags"][-1]
    out += mutable[last["off"] + len(last["raw"]):]
    expected_body_length = len(body) + sum(len(raw) for raw in blank_raws)
    if len(out) != expected_body_length:
        raise AssertionError("unexpected output body length")
    write_swf(info, bytes(out), output_path)

    # Read back and compare the complete tag stream, including inserted masks.
    check = R.parse_swf(str(output_path))
    if [tag["raw"] for tag in check["tags"]] != expected_raw:
        raise AssertionError("output tag stream differs from the intended byte-exact construction")
    if len(check["tags"]) != len(info["tags"]) + len(blank_raws):
        raise AssertionError("tag count changed unexpectedly")
    if len(check["shapes"]) != len(info["shapes"]) + len(blank_raws):
        raise AssertionError("shape count changed unexpectedly")

    # Every hand shape differs only inside its original color records.
    for cid in HAND_SHAPE_IDS:
        old_tag = info["shapes"][cid]["tag"]
        new_tag = check["shapes"][cid]["tag"]
        old_payload = body[old_tag["pos"]:old_tag["pos"] + old_tag["len"]]
        new_payload = check["body"][new_tag["pos"]:new_tag["pos"] + new_tag["len"]]
        if len(old_payload) != len(new_payload):
            raise AssertionError(f"shape length changed for {cid}")
        _actual, refs = S.shape_color_refs(body, old_tag)
        color_ranges = [(ref.offset - old_tag["pos"], len(ref.rgba)) for ref in refs]
        for index, (old_byte, new_byte) in enumerate(zip(old_payload, new_payload)):
            if old_byte != new_byte and not any(start <= index < start + width for start, width in color_ranges):
                raise AssertionError(f"non-color byte changed in hand shape {cid} at {index}")
        _actual, new_refs = S.shape_color_refs(check["body"], new_tag)
        for ref in new_refs:
            if tuple(ref.rgba[:3]) not in SKIN_COLORS | {BLACK}:
                raise AssertionError(f"non-skin color remains in hand shape {cid}: {rgb_hex(ref.rgba)}")
        E.decode_shape(check["body"], new_tag["pos"], new_tag["type"])

    # Empty masks must parse and must not retain references to the gray shapes.
    for old_cid, new_cid in blank_map.items():
        tag = check["shapes"][new_cid]["tag"]
        _actual, refs = S.shape_color_refs(check["body"], tag)
        if refs:
            raise AssertionError(f"blank mask {new_cid} unexpectedly contains colors")
        E.decode_shape(check["body"], tag["pos"], tag["type"])
        if F.find_references(check, old_cid):
            raise AssertionError(f"gray shape {old_cid} is still referenced")
        if not F.find_references(check, new_cid):
            raise AssertionError(f"blank mask {new_cid} has no replacement reference")

    counts = collections.Counter(cid for _kind, cid in F.definitions(check))
    duplicates = {cid: count for cid, count in counts.items() if count > 1}
    if duplicates:
        raise AssertionError(f"duplicate definition IDs: {duplicates}")
    missing_references = validate_character_references(check)
    if missing_references:
        raise AssertionError(f"missing character references: {missing_references}")
    if info["shapes"][2528]["tag"]["raw"] != check["shapes"][2528]["tag"]["raw"]:
        raise AssertionError("mouth shape changed")

    report = {
        "status": "CANDIDATE_DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL",
        "input": str(input_path),
        "input_sha256": sha256(input_path),
        "output": str(output_path),
        "output_sha256": sha256(output_path),
        "output_bytes": output_path.stat().st_size,
        "construction": "33 hand shapes in skin tones; 7 gray forearm shapes masked with empty definitions",
        "hand_shape_ids": list(HAND_SHAPE_IDS),
        "hand_color_references": hand_color_refs,
        "skin_color_patches": len(skin_changes),
        "skin_colors": [rgb_hex(SKIN_MAIN), rgb_hex(SKIN_SHADOW), rgb_hex(SKIN_LIGHT)],
        "black_outlines_preserved": True,
        "hidden_forearm_shape_ids": list(FOREARM_SHAPE_IDS),
        "blank_shape_ids": {str(old): new for old, new in blank_map.items()},
        "hidden_place_references": len(hidden_references),
        "hidden_sprite_ids": sorted(hidden_sprite_ids),
        "blank_shape_bounds_preserved": True,
        "original_definitions_retained": True,
        "sprite_timelines_retained_except_cid_substitutions": True,
        "geometry_and_non_color_bytes_unchanged": True,
        "mouth_shape_2528_unchanged": True,
        "tags": len(check["tags"]),
        "shapes": len(check["shapes"]),
        "duplicate_definition_ids": duplicates,
        "missing_character_references": missing_references,
        "in_game_rig_validated": False,
        "in_game_crash_validated": False,
        "visual_scope": "Hands use skin tones; gray forearm shapes are masked, not deleted. This is not exact reference artwork.",
        "changes": skin_changes,
        "hidden_references_detail": hidden_references,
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
    summary = {key: value for key, value in report.items() if key not in {"changes", "hidden_references_detail"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
