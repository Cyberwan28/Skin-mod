#!/usr/bin/env python3
"""Repair the duplicated character ID in the Toji session candidate.

The candidate's clone step allocated shape 2498 although sprite 2498 already
exists (a_Foot1Bent_Mikey).  This repair changes only that newly cloned shape
and its single PlaceObject reference.  It is a diagnostic repair, not an
in-game validation.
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

SHAPE_TYPES = {2, 22, 32, 83}
PLACE_TYPES = {4, 26, 70, 94}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def encode_tag(tag_type: int, content: bytes) -> bytes:
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 63)
            + struct.pack("<I", len(content)) + content)


def iter_records(body: bytes, start: int, end: int):
    pos = start
    while pos < end:
        off = pos
        header, = struct.unpack_from("<H", body, pos)
        pos += 2
        tag_type, length = header >> 6, header & 63
        if length == 63:
            length, = struct.unpack_from("<I", body, pos)
            pos += 4
        yield {
            "type": tag_type,
            "off": off,
            "pos": pos,
            "len": length,
            "raw": body[off:pos + length],
        }
        pos += length
        if tag_type == 0:
            return
    raise ValueError("unterminated tag list")


def definition_id(info: dict, tag: dict) -> int:
    return R.BitReader(info["body"], tag["pos"]).u16()


def definitions(info: dict):
    result = []
    for tag in info["tags"]:
        if tag["type"] in SHAPE_TYPES | {39}:
            result.append((tag["type"], definition_id(info, tag)))
    return result


def place_cid(payload: bytes, tag_type: int) -> int:
    """Read a character ID in the PlaceObject tags used by this candidate.

    The candidate contains only PlaceObject2 tags with flags 3 or 6.  Refuse
    to guess if another layout is encountered; the repair must remain
    byte-precise rather than silently rewriting an unsupported tag.
    """
    if tag_type == 4:
        return struct.unpack_from("<H", payload, 0)[0]
    if tag_type != 26:
        raise ValueError(f"unsupported PlaceObject tag {tag_type}")
    if payload[0] not in (3, 6):
        raise ValueError(f"unsupported PlaceObject2 flags {payload[0]}")
    return struct.unpack_from("<H", payload, 3)[0]


def set_place_cid(payload: bytearray, tag_type: int, cid: int) -> None:
    if tag_type == 4:
        struct.pack_into("<H", payload, 0, cid)
    else:
        struct.pack_into("<H", payload, 3, cid)


def find_references(info: dict, wanted: int):
    body = info["body"]
    refs = []

    def scan(start: int, end: int, parent):
        for rec in iter_records(body, start, end):
            if rec["type"] in PLACE_TYPES:
                payload = body[rec["pos"]:rec["pos"] + rec["len"]]
                if place_cid(payload, rec["type"]) == wanted:
                    refs.append((parent, rec))
            if rec["type"] == 39:
                br = R.BitReader(body, rec["pos"])
                sid = br.u16()
                br.u16()  # frame count
                scan(rec["pos"] + 4, rec["pos"] + rec["len"], sid)

    scan(info["header_len"], len(body), None)
    return refs


def rewrite_sprite(info: dict, target: dict, old: int, new: int):
    body = info["body"]
    content = body[target["pos"]:target["pos"] + target["len"]]
    out = bytearray(content[:4])  # sprite ID and frame count
    changed = 0
    for rec in iter_records(body, target["pos"] + 4,
                            target["pos"] + target["len"]):
        if rec["type"] == 0:
            out += encode_tag(0, b"")
            break
        payload = bytearray(body[rec["pos"]:rec["pos"] + rec["len"]])
        modified = False
        if rec["type"] in PLACE_TYPES:
            if place_cid(payload, rec["type"]) == old:
                set_place_cid(payload, rec["type"], new)
                changed += 1
                modified = True
        out += encode_tag(rec["type"], bytes(payload)) if modified else rec["raw"]
    else:
        raise ValueError("sprite has no End tag")
    return encode_tag(39, bytes(out)), changed


def write_swf(info: dict, body: bytes, path: Path) -> None:
    header = info["sig"] + bytes([info["ver"]]) + struct.pack("<I", 8 + len(body))
    if info["sig"] == b"CWS":
        data = header + zlib.compress(body, 9)
    elif info["sig"] == b"FWS":
        data = header + body
    else:
        raise ValueError(f"unsupported SWF signature {info['sig']!r}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("base", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    info = R.parse_swf(str(args.input))
    base = R.parse_swf(str(args.base))
    body = info["body"]
    defs = definitions(info)
    counts = collections.Counter(cid for _kind, cid in defs)
    duplicates = {cid for cid, count in counts.items() if count > 1}
    new_shape_ids = set(info["shapes"]) - set(base["shapes"])
    collisions = duplicates & new_shape_ids
    if len(duplicates) != 1 or len(collisions) != 1:
        raise AssertionError(f"unexpected duplicate IDs: {sorted(duplicates)}")
    old = next(iter(collisions))
    all_ids = {cid for _kind, cid in defs}
    new = max(all_ids) + 1
    if new > 65535 or new in all_ids:
        raise AssertionError(f"cannot allocate fresh character ID {new}")

    shape_matches = [
        tag for tag in info["tags"]
        if tag["type"] in SHAPE_TYPES
        and definition_id(info, tag) == old
        and old in new_shape_ids
    ]
    if len(shape_matches) != 1:
        raise AssertionError("expected exactly one cloned shape with the colliding ID")
    shape_tag = shape_matches[0]

    refs = find_references(info, old)
    if len(refs) != 1 or refs[0][0] is None:
        raise AssertionError(f"expected one sprite-local reference, got {refs}")
    parent_sid, _reference = refs[0]
    sprite_matches = [
        tag for tag in info["tags"]
        if tag["type"] == 39 and definition_id(info, tag) == parent_sid
    ]
    if len(sprite_matches) != 1:
        raise AssertionError("could not identify the referencing sprite")
    sprite_tag = sprite_matches[0]

    base_sprites = {
        definition_id(base, tag): tag["raw"]
        for tag in base["tags"] if tag["type"] == 39
    }
    if parent_sid not in base_sprites or base_sprites[parent_sid] == sprite_tag["raw"]:
        raise AssertionError("reference does not belong to a modified sprite")

    # Rewrite only the cloned shape header and the one referencing sprite.
    shape_payload = bytearray(body[shape_tag["pos"]:shape_tag["pos"] + shape_tag["len"]])
    struct.pack_into("<H", shape_payload, 0, new)
    new_shape_raw = encode_tag(shape_tag["type"], bytes(shape_payload))
    new_sprite_raw, changed_refs = rewrite_sprite(info, sprite_tag, old, new)
    if changed_refs != 1:
        raise AssertionError(f"expected one rewritten reference, got {changed_refs}")

    target_offsets = {shape_tag["off"], sprite_tag["off"]}
    out_body = bytearray(body[:info["header_len"]])
    for tag in info["tags"]:
        if tag["off"] == shape_tag["off"]:
            out_body += new_shape_raw
        elif tag["off"] == sprite_tag["off"]:
            out_body += new_sprite_raw
        else:
            out_body += tag["raw"]
    last = info["tags"][-1]
    out_body += body[last["off"] + len(last["raw"]):]
    write_swf(info, bytes(out_body), args.output)

    # Re-read the actual output and validate the character-ID namespace and
    # every display-list reference, not just the parser's ability to open it.
    check = R.parse_swf(str(args.output))
    check_defs = definitions(check)
    check_counts = collections.Counter(cid for _kind, cid in check_defs)
    remaining = {cid for cid, count in check_counts.items() if count > 1}
    if remaining:
        raise AssertionError(f"duplicate IDs remain: {sorted(remaining)}")
    check_ids = {cid for _kind, cid in check_defs}
    missing = []
    # Scan all references without relying on the wanted-ID helper.
    def check_refs(start: int, end: int):
        for rec in iter_records(check["body"], start, end):
            if rec["type"] in PLACE_TYPES:
                payload = check["body"][rec["pos"]:rec["pos"] + rec["len"]]
                cid = place_cid(payload, rec["type"])
                if cid not in check_ids:
                    missing.append(cid)
            if rec["type"] == 39:
                br = R.BitReader(check["body"], rec["pos"])
                br.u16()
                br.u16()
                check_refs(rec["pos"] + 4, rec["pos"] + rec["len"])
    check_refs(check["header_len"], len(check["body"]))
    if missing:
        raise AssertionError(f"missing character references: {sorted(set(missing))}")

    # All tags other than the two intended targets must remain byte-identical.
    if len(check["tags"]) != len(info["tags"]):
        raise AssertionError("tag count changed")
    for before, after in zip(info["tags"], check["tags"]):
        if before["off"] not in target_offsets and before["raw"] != after["raw"]:
            raise AssertionError(f"unexpected tag change at {before['off']}")
    old_payload = body[shape_tag["pos"]:shape_tag["pos"] + shape_tag["len"]]
    new_shape = next(tag for tag in check["tags"]
                     if tag["type"] in SHAPE_TYPES
                     and definition_id(check, tag) == new)
    new_payload = check["body"][new_shape["pos"]:new_shape["pos"] + new_shape["len"]]
    if old_payload[2:] != new_payload[2:]:
        raise AssertionError("cloned shape artwork changed during ID repair")

    report = {
        "status": "CANDIDATE_DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL",
        "input": str(args.input),
        "base": str(args.base),
        "output": str(args.output),
        "input_sha256": sha256(args.input),
        "output_sha256": sha256(args.output),
        "output_bytes": args.output.stat().st_size,
        "repair": "reassign cloned shape character ID; preserve sprite and artwork",
        "old_cloned_shape_id": old,
        "new_cloned_shape_id": new,
        "referencing_sprite_id": parent_sid,
        "rewritten_placeobject_references": changed_refs,
        "duplicate_definition_ids_before": sorted(duplicates),
        "duplicate_definition_ids_after": sorted(remaining),
        "missing_character_references_after": sorted(set(missing)),
        "structural_reread": True,
        "in_game_rig_validated": False,
        "in_game_crash_validated": False,
    }
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
