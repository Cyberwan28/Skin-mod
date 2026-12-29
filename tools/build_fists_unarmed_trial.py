#!/usr/bin/env python3
"""Build a review-only Black Light trial for the current-base Fists/Unarmed SWFs.

The current base files retain many SymbolClass names without local definitions.
This script recreates only an explicit allowlist of old attack-effect sprites,
using the existing base SymbolClass IDs and fresh IDs for imported shapes.  It
also recolors the small set of local base-attack shapes.  It never writes to a
source or protected SWF and does not claim gameplay validation.

Run from the repository root:
    python3 tools/build_fists_unarmed_trial.py
"""

from __future__ import annotations

import hashlib
import json
import struct
import sys
import zipfile
import zlib
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replace_shapes_in_swf as R  # noqa: E402
import export_swf_shapes_svg as E  # noqa: E402
import swf_recolor as S  # noqa: E402

BASE_DIR = ROOT / "Mod a faire" / "Fichiers du jeu de base" / "bones"
OLD_DIR = (
    ROOT / "Mod a faire" / "Fichier modifier a adapter" /
    "black_light_attacks_v003" / "black_light_attacks_v0.0.3" / "bones"
)
DEFAULT_WORK = Path("/tmp/fists-unarmed-current-base")
DEFAULT_ZIP = ROOT / "downloads-work" / "black-light-fists-unarmed-current-base-TRIAL.zip"

# These are deliberately not name-pattern selectors.  They are the ordinary
# Fists attack effects present in the old source and current SymbolClass table.
# The two AirHeavy rows are explicit old-name -> current-name aliases; the
# old names contain FistsTempAnimation while the current names do not.
FISTS_IMPORT = [
    ("a_SwooshFistsAttackUp", "a_SwooshFistsAttackUp"),
    ("a_SwooshFAttackAirDownHeavy2", "a_SwooshFAttackAirDownHeavy2"),
    ("a_FFXAttackDown_Front", "a_FFXAttackDown_Front"),
    ("a_FFXAttackDown_Rear", "a_FFXAttackDown_Rear"),
    ("a_SwooshFMultiFist", "a_SwooshFMultiFist"),
    ("a_SwooshFAttackNeutral", "a_SwooshFAttackNeutral"),
    ("a_SwooshFAttackAir4Hitb", "a_SwooshFAttackAir4Hitb"),
    ("a_SwooshFAttackAir4Hit", "a_SwooshFAttackAir4Hit"),
    ("a_SwooshFickAttackMisc3", "a_SwooshFickAttackMisc3"),
    ("a_SwooshFAttackSideb", "a_SwooshFAttackSideb"),
    ("a_SwooshFsomgt", "a_SwooshFsomgt"),
    ("a_SwooshFAttackAirDownHeavyHitGround", "a_SwooshFAttackAirDownHeavyHitGround"),
    ("a_SwooshFickAttackMiscExplosion", "a_SwooshFickAttackMiscExplosion"),
    ("a__FistsTempAnimation_AirHeavyDownSFX1", "a_AirHeavyDownSFX1"),
    ("a__FistsTempAnimation_AirHeavyDownSFX2", "a_AirHeavyDownSFX2"),
]
FISTS_LOCAL = [
    "a_SwooshFAttackUpSmash",
    "a_SwooshFSmashSidebee",
    "a_SwooshFSmashDowna",
    "a_SwooshFSmashDownb",
]

# Unarmed item/Horn sprites are intentionally not in this list.  The request is
# for base attacks, not a broad import of the old item artwork.
UNARMED_IMPORT = [
    ("a_SwooshKAttackUpSmash", "a_SwooshKAttackUpSmash"),
    ("a_SwooshKSmashSideb", "a_SwooshKSmashSideb"),
    ("a_SwooshKSmashSidea", "a_SwooshKSmashSidea"),
    ("a_SwooshKAttackSideb", "a_SwooshKAttackSideb"),
    ("a_SwooshKSmashDowna", "a_SwooshKSmashDowna"),
    ("a_SwooshKSmashDownb", "a_SwooshKSmashDownb"),
    ("a_SwooshKCombo4b", "a_SwooshKCombo4b"),
    ("a_SwooshKCombo4a", "a_SwooshKCombo4a"),
    ("a_SwooshKCombo3a", "a_SwooshKCombo3a"),
    ("a_SwooshKCombo3b", "a_SwooshKCombo3b"),
    ("a_SwooshKCombo2a", "a_SwooshKCombo2a"),
    ("a_SwooshKCombo2b", "a_SwooshKCombo2b"),
    ("a_SwooshKCombo1a", "a_SwooshKCombo1a"),
    ("a_SwooshKCombo1b", "a_SwooshKCombo1b"),
    ("a_SwooshKAirAttackUp", "a_SwooshKAirAttackUp"),
    ("a_SwooshKickAttackAirSide2", "a_SwooshKickAttackAirSide2"),
    ("a_SwooshKAirAttackHit", "a_SwooshKAirAttackHit"),
    ("a_SwooshKAirAttack", "a_SwooshKAirAttack"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def symbol_names(info: dict) -> dict[int, str]:
    return E.sprite_names(info["body"], info["tags"])


def sprite_tags(info: dict) -> dict[int, dict]:
    out = {}
    for tag in info["tags"]:
        if tag["type"] != 39:
            continue
        cid = struct.unpack_from("<H", info["body"], tag["pos"])[0]
        if cid in out:
            raise ValueError(f"duplicate sprite ID {cid}")
        out[cid] = tag
    return out


def nested_tag_records(info: dict, sprite_tag: dict):
    """Yield (type, payload offset, payload length, header offset)."""
    body = info["body"]
    start = sprite_tag["pos"]
    end = start + sprite_tag["len"]
    if end > len(body) or sprite_tag["len"] < 4:
        raise ValueError("invalid DefineSprite bounds")
    p = start + 4  # sprite ID and frame count
    while p < end:
        hpos = p
        if p + 2 > end:
            raise ValueError("truncated nested tag header")
        header = struct.unpack_from("<H", body, p)[0]
        p += 2
        typ = header >> 6
        length = header & 0x3F
        if length == 0x3F:
            if p + 4 > end:
                raise ValueError("truncated long nested tag header")
            length = struct.unpack_from("<I", body, p)[0]
            p += 4
        if p + length > end:
            raise ValueError("nested tag exceeds sprite")
        yield typ, p, length, hpos
        p += length
        if typ == 0:
            if p != end:
                raise ValueError("trailing bytes after nested End tag")
            return
    raise ValueError("sprite has no nested End tag")


def place_refs(info: dict, sprite_tag: dict) -> list[tuple[int, int]]:
    """Return (absolute character-ID offset, character ID) for placements."""
    refs = []
    for typ, p, length, _hpos in nested_tag_records(info, sprite_tag):
        if typ == 4:  # PlaceObject: CharacterID, Depth, ...
            if length < 4:
                raise ValueError("short PlaceObject")
            refs.append((p, struct.unpack_from("<H", info["body"], p)[0]))
        elif typ == 26:  # PlaceObject2
            if length < 3:
                raise ValueError("short PlaceObject2")
            flags = info["body"][p]
            if flags & 0x02:
                if length < 5:
                    raise ValueError("short PlaceObject2 character")
                refs.append((p + 3, struct.unpack_from("<H", info["body"], p + 3)[0]))
        elif typ in (70, 94):
            raise ValueError(f"unsupported nested placement tag {typ}")
    return refs


def one_by_name(names: dict[int, str], name: str) -> int:
    matches = [cid for cid, candidate in names.items() if candidate == name]
    if len(matches) != 1:
        raise ValueError(f"expected one SymbolClass name {name!r}, got {matches}")
    return matches[0]


def direct_shape_refs(info: dict, sprite_tag: dict) -> set[int]:
    refs = place_refs(info, sprite_tag)
    if not refs:
        raise ValueError("selected sprite has no placement references")
    shapes = set()
    for _offset, cid in refs:
        if cid not in info["shapes"]:
            raise ValueError(f"nested/non-shape reference {cid} in selected sprite")
        shapes.add(cid)
    return shapes


def patch_raw(tag: dict, raw: bytearray, absolute_offset: int, data: bytes) -> None:
    header_len = tag["pos"] - tag["off"]
    rel = header_len + absolute_offset - tag["pos"]
    if rel < header_len or rel + len(data) > len(raw):
        raise ValueError("patch lies outside tag")
    raw[rel:rel + len(data)] = data


def recolored_shape_raw(info: dict, old_cid: int, new_cid: int | None = None):
    tag = info["shapes"][old_cid]["tag"]
    actual, refs = S.shape_color_refs(info["body"], tag)
    if actual != old_cid:
        raise ValueError(f"shape ID mismatch {actual} != {old_cid}")
    raw = bytearray(tag["raw"])
    if new_cid is not None:
        patch_raw(tag, raw, tag["pos"], struct.pack("<H", new_cid))
    changed = 0
    for ref in refs:
        new = S.black_color(ref.rgba, "black")
        if new != ref.rgba:
            patch_raw(tag, raw, ref.offset, new)
            changed += 1
    return bytes(raw), changed, len(refs)


def remapped_sprite_raw(info: dict, old_sid: int, new_sid: int, shape_map: dict[int, int]):
    tag = sprite_tags(info)[old_sid]
    raw = bytearray(tag["raw"])
    patch_raw(tag, raw, tag["pos"], struct.pack("<H", new_sid))
    refs = place_refs(info, tag)
    for offset, cid in refs:
        if cid not in shape_map:
            raise ValueError(f"unmapped shape reference {cid} in sprite {old_sid}")
        patch_raw(tag, raw, offset, struct.pack("<H", shape_map[cid]))
    return bytes(raw), len(refs)


def write_swf(info: dict, raw_tags: list[bytes], output: Path) -> None:
    body = bytearray(info["body"][: info["header_len"]])
    for raw in raw_tags:
        body.extend(raw)
    if info["sig"] == b"CWS":
        header = b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(body))
        payload = zlib.compress(bytes(body), 9)
    elif info["sig"] == b"FWS":
        header = b"FWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(body))
        payload = bytes(body)
    else:
        raise ValueError(f"unsupported SWF signature {info['sig']!r}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(header + payload)


def build_trial(label: str, base_path: Path, old_path: Path, imports, local_names, output: Path):
    base = R.parse_swf(str(base_path))
    old = R.parse_swf(str(old_path))
    base_names = symbol_names(base)
    old_names = symbol_names(old)
    base_sprites = sprite_tags(base)
    old_sprites = sprite_tags(old)
    base_by_name = defaultdict(list)
    old_by_name = defaultdict(list)
    for cid, name in base_names.items():
        base_by_name[name].append(cid)
    for cid, name in old_names.items():
        old_by_name[name].append(cid)

    imported = []
    imported_old_sids = set()
    imported_target_sids = set()
    for old_name, target_name in imports:
        old_matches = old_by_name.get(old_name, [])
        target_matches = base_by_name.get(target_name, [])
        if len(old_matches) != 1 or len(target_matches) != 1:
            raise ValueError(f"ambiguous/missing mapping {old_name!r} -> {target_name!r}")
        old_sid, target_sid = old_matches[0], target_matches[0]
        if old_sid not in old_sprites:
            raise ValueError(f"old symbol {old_name} is not a local sprite")
        if target_sid in base_sprites or target_sid in base["shapes"]:
            raise ValueError(f"target {target_name} already has a local definition")
        if old_sid in imported_old_sids or target_sid in imported_target_sids:
            raise ValueError(f"duplicate imported mapping {old_name}")
        imported_old_sids.add(old_sid)
        imported_target_sids.add(target_sid)
        imported.append((old_sid, target_sid, old_name, target_name))

    local = []
    local_shape_users = defaultdict(set)
    for sid, tag in base_sprites.items():
        for _offset, cid in place_refs(base, tag):
            if cid in base["shapes"]:
                local_shape_users[cid].add(sid)
    local_shape_ids = set()
    for name in local_names:
        matches = base_by_name.get(name, [])
        old_matches = old_by_name.get(name, [])
        if len(matches) != 1 or len(old_matches) != 1:
            raise ValueError(f"ambiguous/missing local mapping {name}")
        sid = matches[0]
        if sid not in base_sprites or old_matches[0] not in old_sprites:
            raise ValueError(f"local target is not a sprite in both files: {name}")
        cids = direct_shape_refs(base, base_sprites[sid])
        # A global recolor is safe only when every user is in the local target
        # set.  The current allowlist has no shared shapes; fail closed if that
        # changes rather than silently recoloring another effect.
        local.append((sid, name, cids))
        local_shape_ids.update(cids)
    local_target_sids = {sid for sid, _name, _cids in local}
    shared = {
        cid: sorted(users - local_target_sids)
        for cid, users in local_shape_users.items()
        if cid in local_shape_ids and users - local_target_sids
    }
    if shared:
        raise ValueError(f"refusing to recolor shapes shared with non-target sprites: {shared}")

    # Existing SymbolClass IDs are retained for imported sprites because the
    # base DefineBinaryData and other references use those IDs.  Only newly
    # imported shapes need fresh character IDs.
    used_ids = set(base_names) | set(base["shapes"]) | set(base_sprites)
    next_id = max(used_ids, default=0) + 1
    shape_map = {}
    for old_sid, _target_sid, _old_name, _target_name in sorted(imported):
        for cid in sorted(direct_shape_refs(old, old_sprites[old_sid])):
            if cid in shape_map:
                continue
            while next_id in used_ids or next_id in shape_map.values():
                next_id += 1
            if next_id > 65535:
                raise ValueError("no character IDs left")
            shape_map[cid] = next_id
            used_ids.add(next_id)
            next_id += 1

    new_tags = []
    color_counts = {}
    color_ref_counts = {}
    for old_cid in sorted(shape_map):
        raw, changed, total = recolored_shape_raw(old, old_cid, shape_map[old_cid])
        new_tags.append(raw)
        color_counts[shape_map[old_cid]] = changed
        color_ref_counts[shape_map[old_cid]] = total
    imported_sprite_rows = []
    for old_sid, target_sid, old_name, target_name in sorted(imported, key=lambda row: row[1]):
        raw, ref_count = remapped_sprite_raw(old, old_sid, target_sid, shape_map)
        new_tags.append(raw)
        imported_sprite_rows.append({
            "old_sprite_id": old_sid,
            "target_sprite_id": target_sid,
            "old_name": old_name,
            "target_name": target_name,
            "shape_references": ref_count,
        })

    base_raw = [tag["raw"] for tag in base["tags"]]
    local_rows = []
    for sid, name, cids in sorted(local):
        for cid in sorted(cids):
            raw, changed, total = recolored_shape_raw(base, cid)
            tag = base["shapes"][cid]["tag"]
            index = base["tags"].index(tag)
            base_raw[index] = raw
            color_counts[cid] = changed
            color_ref_counts[cid] = total
        local_rows.append({"sprite_id": sid, "name": name, "shape_ids": sorted(cids)})

    # Definitions must precede DoABC and SymbolClass.  All original non-target
    # tags remain byte-for-byte unchanged and in their original order.
    insert_at = next((i for i, tag in enumerate(base["tags"]) if tag["type"] == 82), len(base["tags"]))
    all_raw = base_raw[:insert_at] + new_tags + base_raw[insert_at:]
    write_swf(base, all_raw, output)

    return {
        "label": label,
        "base": str(base_path.relative_to(ROOT)),
        "old": str(old_path.relative_to(ROOT)),
        "output": str(output),
        "base_sha256": sha256(base_path),
        "old_sha256": sha256(old_path),
        "output_sha256": sha256(output),
        "imported_sprites": imported_sprite_rows,
        "local_sprites": local_rows,
        "shape_map_old_to_new": shape_map,
        "selected_shape_count": len(color_counts),
        "selected_shape_ids": sorted(color_counts),
        "rgb_records_changed": sum(color_counts.values()),
        "rgb_records_total": sum(color_ref_counts.values()),
        "base_tag_count": len(base["tags"]),
        "output_tag_count": len(all_raw),
        "base_shape_count": len(base["shapes"]),
        "output_shape_count": len(base["shapes"]) + len(shape_map),
        "base_sprite_count": len(base_sprites),
        "output_sprite_count": len(base_sprites) + len(imported),
        "symbolclass_unchanged": True,
        "gameplay_validated": False,
        "installed": False,
    }


def main() -> int:
    work = DEFAULT_WORK
    work.mkdir(parents=True, exist_ok=True)
    fists_out = work / "bones" / "Bones_Fists.swf"
    unarmed_out = work / "bones" / "Bones_Unarmed.swf"
    reports = [
        build_trial(
            "Fists", BASE_DIR / "Bones_Fists.swf", OLD_DIR / "Bones_Fists.swf",
            FISTS_IMPORT, FISTS_LOCAL, fists_out,
        ),
        build_trial(
            "Unarmed", BASE_DIR / "Bones_Unarmed.swf", OLD_DIR / "Bones_Unarmed.swf",
            UNARMED_IMPORT, [], unarmed_out,
        ),
    ]
    report = {
        "status": "review-only structural trial; not installed and not gameplay-validated",
        "scope": {
            "Fists": "19 ordinary base attack effects: 4 local recolors + 15 recreated symbols",
            "Unarmed": "18 base attack sprites recreated; 3 item/Horn sprites excluded",
        },
        "files": reports,
    }
    (work / "selection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    readme = """Black Light Fists/Unarmed current-base structural TRIAL

This is not an installed mod and has not been validated in gameplay.
It contains only Bones_Fists.swf and Bones_Unarmed.swf.
Fists: 19 ordinary base attack effects (4 local recolors, 15 recreated symbols).
Unarmed: 18 base attack sprites recreated; 3 item/Horn sprites excluded.
Sources are preserved. See selection.json for exact mappings and counts.
"""
    (work / "README.txt").write_text(readme, encoding="utf-8")

    # The ZIP is a deliverable; the working SWFs stay in /tmp rather than Git.
    # Keep selection.json and validation.json identical inside the archive.
    # The ZIP hash is reported outside the archive to avoid recursive metadata.
    report["zip"] = str(DEFAULT_ZIP.relative_to(ROOT))
    (work / "selection.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    DEFAULT_ZIP.parent.mkdir(parents=True, exist_ok=True)
    members = ("README.txt", "selection.json", "bones/Bones_Fists.swf", "bones/Bones_Unarmed.swf")
    with zipfile.ZipFile(DEFAULT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative in members:
            archive.write(work / relative, relative)
        archive.writestr("validation.json", (work / "selection.json").read_bytes())
    with zipfile.ZipFile(DEFAULT_ZIP) as archive:
        bad = archive.testzip()
        if bad:
            raise RuntimeError(f"ZIP CRC failure: {bad}")
        if len(archive.namelist()) != len(set(archive.namelist())):
            raise RuntimeError("duplicate ZIP member")
        for relative in members:
            if archive.read(relative) != (work / relative).read_bytes():
                raise RuntimeError(f"ZIP content mismatch: {relative}")
        if archive.read("validation.json") != (work / "selection.json").read_bytes():
            raise RuntimeError("ZIP validation content mismatch")

    report["zip_sha256"] = sha256(DEFAULT_ZIP)
    report["zip_bytes"] = DEFAULT_ZIP.stat().st_size
    # This external build report is not embedded in the ZIP.
    (work / "build_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
