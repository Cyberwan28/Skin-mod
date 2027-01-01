#!/usr/bin/env python3
"""Replace Toji hand shapes with the supplied reference glove artwork.

The input is the published SKIN_NO_GRAY_FOREARMS diagnostic.  The 33 hand
shape definitions are replaced by DefineShape3 bitmap fills using the
transparent reference PNG.  Existing character IDs, bounds, sprite timelines,
forearm masks, and the mouth are retained.  This is a diagnostic artifact,
not an in-game validated or installable skin.

Requires Pillow.  Run with the workspace Python environment, for example:
    PYTHONPATH=/tmp/toji-work/pydeps python3 tools/patch_toji_reference_gloves.py
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import struct
import sys
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import fix_toji_candidate_character_ids as F

INPUT_SHA256 = "412d3526a2c7f42041660689aaab10250ae29e38a7e6773a72911caefde44f12"
DEFAULT_INPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_SKIN_NO_GRAY_FOREARMS.swf"
DEFAULT_REFERENCE = ROOT / "review_toji_visual" / "reference-toji.png"
DEFAULT_OUTPUT = ROOT / "review_toji_visual" / "Gfx_TechnoNinja_Toji_session_CANDIDATE_REFERENCE_GLOVES_DO_NOT_INSTALL.swf"
DEFAULT_REPORT = ROOT / "review_toji_visual" / "toji_session_candidate_reference_gloves.json"

REGIONS = {
    "open": (680, 255, 825, 550),
    "small": (815, 305, 955, 500),
    "large": (945, 380, 1120, 645),
}
OPEN_IDS = (
    1208, 1240, 1272, 1304, 1336, 1368, 1400, 1496, 1528,
    1560, 1592, 1624, 1656, 1688, 1784, 1816, 1848,
)
OPEN_ROTATIONS = {
    1208: 270, 1240: 180, 1272: 270, 1304: 270, 1336: 270,
    1368: 270, 1400: 270, 1496: 270, 1528: 270, 1560: 270,
    1592: 180, 1624: 180, 1656: 180, 1688: 180, 1784: 270,
    1816: 270, 1848: 270,
}
LARGE_IDS = (1432, 1464, 1720, 1752)
SMALL_IDS = (2028, 2060, 2092, 2124, 2156, 2188, 2220, 2252,
             2284, 2316, 2380)
ROTATIONS = {
    **OPEN_ROTATIONS,
    **{cid: 90 for cid in LARGE_IDS},
    **{cid: 0 for cid in SMALL_IDS},
    2348: 270,
}
HAND_IDS = tuple(OPEN_IDS + LARGE_IDS + SMALL_IDS + (2348,))
GRAY_SHAPE_IDS = (177, 209, 241, 273, 1880, 1922, 1962)
BLANK_SHAPE_IDS = (2536, 2537, 2538, 2539, 2540, 2541, 2542)
SHAPE_TYPES = {2, 22, 32, 83}
BITMAP_TYPES = {20, 36}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode_tag(tag_type: int, content: bytes = b"") -> bytes:
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 63)
            + struct.pack("<I", len(content)) + content)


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


def _largest_alpha_component(crop: Image.Image) -> Image.Image:
    """Isolate the main artwork and discard neighboring reference fragments."""
    alpha = crop.getchannel("A")
    w, h = crop.size
    pixels = alpha.load()
    seen: set[tuple[int, int]] = set()
    components: list[list[tuple[int, int]]] = []
    for y in range(h):
        for x in range(w):
            if pixels[x, y] == 0 or (x, y) in seen:
                continue
            stack = [(x, y)]
            seen.add((x, y))
            points = []
            while stack:
                xx, yy = stack.pop()
                points.append((xx, yy))
                for dy in (-1, 0, 1):
                    for dx in (-1, 0, 1):
                        nx, ny = xx + dx, yy + dy
                        if (0 <= nx < w and 0 <= ny < h
                                and (nx, ny) not in seen and pixels[nx, ny] > 0):
                            seen.add((nx, ny))
                            stack.append((nx, ny))
            if len(points) > 5:
                components.append(points)
    if not components:
        raise ValueError("reference region has no visible artwork")
    main = max(components, key=len)
    mask = Image.new("L", crop.size, 0)
    mask_pixels = mask.load()
    for x, y in main:
        mask_pixels[x, y] = 255
    isolated = crop.copy()
    isolated.putalpha(ImageChops.multiply(alpha, mask))
    bbox = mask.getbbox()
    if bbox is None:
        raise ValueError("reference component is empty")
    margin = 2
    bbox = (max(0, bbox[0] - margin), max(0, bbox[1] - margin),
            min(w, bbox[2] + margin), min(h, bbox[3] + margin))
    return isolated.crop(bbox)


def reference_images(reference: Path, work: Path) -> dict[str, Image.Image]:
    source = Image.open(reference).convert("RGBA")
    images = {}
    for name, region in REGIONS.items():
        part = _largest_alpha_component(source.crop(region))
        images[name] = part
        part.save(work / f"reference_{name}.png")
    # The open-hand reference includes a long bare forearm.  Keep its ragged
    # wrap edge and hand, removing the middle wrap section and the long forearm.
    full = images["open"]
    if full.size != (120, 279):
        raise ValueError(f"unexpected open reference size: {full.size}")
    top = full.crop((0, 85, 120, 120))
    bottom = full.crop((0, 160, 120, 279))
    overlap = 10
    composite = Image.new("RGBA", (120, top.height + bottom.height - overlap), (0, 0, 0, 0))
    composite.alpha_composite(top, (0, 0))
    composite.alpha_composite(bottom, (0, top.height - overlap))
    images["open"] = composite
    composite.save(work / "reference_open_composite.png")
    return images


def bitmap_tag(image: Image.Image, character_id: int) -> bytes:
    """DefineBitsLossless2 format 5 with premultiplied ARGB pixels."""
    image = image.convert("RGBA")
    w, h = image.size
    raw = bytearray()
    for r, g, b, a in image.getdata():
        raw += bytes((a, (r * a + 127) // 255,
                      (g * a + 127) // 255, (b * a + 127) // 255))
    content = struct.pack("<HBHH", character_id, 5, w, h) + zlib.compress(bytes(raw), 9)
    return encode_tag(36, content)


def bitmap_matrix(bounds: tuple[int, int, int, int], image: Image.Image,
                  fill: float = 0.96) -> tuple[float, float, float, float, int, int]:
    """Fit without distortion and center on the original shape canvas."""
    x1, x2, y1, y2 = bounds
    scale = min((x2 - x1) / (20 * image.width),
                (y2 - y1) / (20 * image.height)) * fill
    a = d = 20 * scale
    destination_w = image.width * a
    destination_h = image.height * d
    cx = (x1 + x2) / 2
    cy = (y1 + y2) / 2
    return (a, 0.0, 0.0, d,
            round(cx - destination_w / 2), round(cy - destination_h / 2))


def replacement_content(cid: int, bounds: tuple[int, int, int, int],
                        bitmap_id: int, image: Image.Image, work: Path,
                        fill: float = 0.96) -> bytes:
    x1, x2, y1, y2 = bounds
    width = (x2 - x1) / 20
    height = (y2 - y1) / 20
    matrix = bitmap_matrix(bounds, image, fill)
    a, _b, _c, d, tx, ty = matrix
    # Geometry is limited to the bitmap destination so a tiled fill cannot
    # paint copies outside the image.  Original bounds remain the pivot/canvas.
    pivot_x = -x1 / 20
    pivot_y = -y1 / 20
    dx1 = tx / 20 + pivot_x
    dx2 = (tx + image.width * a) / 20 + pivot_x
    dy1 = ty / 20 + pivot_y
    dy2 = (ty + image.height * d) / 20 + pivot_y
    svg = work / f"rectangle_{cid}.svg"
    svg.write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">
<path d="M{dx1} {dy1} L{dx2} {dy1} L{dx2} {dy2} L{dx1} {dy2} Z" fill="#ff00ff"/>
</svg>''')
    parsed = R.parse_svg_shapes(str(svg))
    return R.build_shape_content(
        cid, bounds, 3, parsed, parsed[2],
        bitmap_fills={"#ff00ff": (0x40, bitmap_id, matrix)}, no_clip=True)


def _definition_ids(info: dict) -> list[int]:
    result = []
    for tag in info["tags"]:
        if tag["type"] in SHAPE_TYPES | BITMAP_TYPES | {39}:
            result.append(R.BitReader(info["body"], tag["pos"]).u16())
    return result


def _validate_character_references(info: dict) -> list[int]:
    ids = set(_definition_ids(info))
    missing: set[int] = set()

    def scan(start: int, end: int) -> None:
        for rec in F.iter_records(info["body"], start, end):
            if rec["type"] in F.PLACE_TYPES:
                payload = info["body"][rec["pos"]:rec["pos"] + rec["len"]]
                cid = F.place_cid(payload, rec["type"])
                if cid not in ids:
                    missing.add(cid)
            if rec["type"] == 39:
                scan(rec["pos"] + 4, rec["pos"] + rec["len"])

    scan(info["header_len"], len(info["body"]))
    return sorted(missing)


def build(input_path: Path, output_path: Path, reference_path: Path,
          work: Path) -> dict:
    if sha256(input_path) != INPUT_SHA256:
        raise ValueError(f"input must be SKIN_NO_GRAY_FOREARMS SHA-256 {INPUT_SHA256}")
    if set(HAND_IDS) != set(ROTATIONS) or len(HAND_IDS) != 33:
        raise AssertionError("hand mapping must contain exactly 33 shapes")
    info = R.parse_swf(str(input_path))
    body = info["body"]
    if any(cid not in info["shapes"] for cid in HAND_IDS):
        raise ValueError("one or more target hand shapes are missing")
    images = reference_images(reference_path, work)
    assignments = {cid: "open" for cid in OPEN_IDS}
    assignments.update({cid: "large" for cid in LARGE_IDS})
    assignments.update({cid: "small" for cid in SMALL_IDS})
    assignments[2348] = "small"

    used = set(_definition_ids(info))
    next_id = 60000
    bitmap_ids: dict[tuple[str, int], int] = {}
    rotated_images: dict[tuple[str, int], Image.Image] = {}
    bitmap_tags = []
    for cid in HAND_IDS:
        key = (assignments[cid], ROTATIONS[cid] % 360)
        if key in bitmap_ids:
            continue
        image = images[key[0]]
        if key[1]:
            image = image.rotate(key[1], expand=True)
        rotated_images[key] = image
        while next_id in used:
            next_id += 1
        if next_id > 65535:
            raise ValueError("no free character ID for bitmap")
        bitmap_ids[key] = next_id
        used.add(next_id)
        bitmap_tags.append(bitmap_tag(image, next_id))
        next_id += 1

    replacements = {}
    for cid in HAND_IDS:
        key = (assignments[cid], ROTATIONS[cid] % 360)
        replacements[cid] = replacement_content(
            cid, info["shapes"][cid]["bounds"], bitmap_ids[key],
            rotated_images[key], work)

    out = bytearray(body[:info["header_len"]])
    expected_raw: list[bytes] = []
    inserted = False
    for tag in info["tags"]:
        if not inserted and tag["type"] in SHAPE_TYPES:
            for raw in bitmap_tags:
                out += raw
                expected_raw.append(raw)
            inserted = True
        cid = None
        if tag["type"] in SHAPE_TYPES:
            cid = R.BitReader(body, tag["pos"]).u16()
        if cid in replacements:
            raw = encode_tag(32, replacements[cid])
        else:
            raw = tag["raw"]
        out += raw
        expected_raw.append(raw)
    if not inserted:
        raise ValueError("could not find insertion point for bitmap tags")
    write_swf(info, bytes(out), output_path)

    check = R.parse_swf(str(output_path))
    if [tag["raw"] for tag in check["tags"]] != expected_raw:
        raise AssertionError("output tag stream differs from intended construction")
    if len(check["tags"]) != len(info["tags"]) + len(bitmap_tags):
        raise AssertionError("unexpected tag count")
    for cid in HAND_IDS:
        new_tag = check["shapes"][cid]["tag"]
        if new_tag["type"] != 32:
            raise AssertionError(f"hand {cid} was not replaced by DefineShape3")
        if check["shapes"][cid]["bounds"] != info["shapes"][cid]["bounds"]:
            raise AssertionError(f"bounds changed for hand {cid}")
        R.decode_shape_content(check["body"], new_tag["pos"], new_tag["len"], new_tag["type"])
        E.decode_shape(check["body"], new_tag["pos"], new_tag["type"])
    for cid, shape in info["shapes"].items():
        if cid not in HAND_IDS and check["shapes"][cid]["tag"]["raw"] != shape["tag"]["raw"]:
            raise AssertionError(f"non-target shape changed: {cid}")
    if info["shapes"][2528]["tag"]["raw"] != check["shapes"][2528]["tag"]["raw"]:
        raise AssertionError("mouth shape changed")

    bitmaps = E.parse_bitmaps(check["body"], check["tags"])
    for key, bid in bitmap_ids.items():
        if bid not in bitmaps or bitmaps[bid].size != rotated_images[key].size:
            raise AssertionError(f"bitmap {bid} did not round-trip")
    duplicates = {cid: count for cid, count in collections.Counter(_definition_ids(check)).items() if count > 1}
    if duplicates:
        raise AssertionError(f"duplicate definition IDs: {duplicates}")
    missing = _validate_character_references(check)
    if missing:
        raise AssertionError(f"missing character references: {missing}")
    for old_cid in GRAY_SHAPE_IDS:
        if F.find_references(check, old_cid):
            raise AssertionError(f"gray forearm shape {old_cid} is still referenced")
    for blank_cid in BLANK_SHAPE_IDS:
        if not F.find_references(check, blank_cid):
            raise AssertionError(f"blank mask {blank_cid} lost its reference")

    return {
        "status": "CANDIDATE_DIAGNOSTIC_NOT_VALIDATED_DO_NOT_INSTALL",
        "input": str(input_path),
        "input_sha256": sha256(input_path),
        "reference": str(reference_path),
        "reference_sha256": sha256(reference_path),
        "output": str(output_path),
        "output_sha256": sha256(output_path),
        "output_bytes": output_path.stat().st_size,
        "construction": "33 hand shapes replaced by transparent reference glove bitmap fills; forearm masks retained",
        "hand_shape_ids": list(HAND_IDS),
        "assignments": {str(cid): assignments[cid] for cid in HAND_IDS},
        "rotations_degrees": {str(cid): ROTATIONS[cid] for cid in HAND_IDS},
        "bitmap_ids": {f"{part}:{angle}": bid for (part, angle), bid in bitmap_ids.items()},
        "bitmap_sizes": {f"{part}:{angle}": list(image.size) for (part, angle), image in rotated_images.items()},
        "bitmap_fit": 0.96,
        "original_bounds_and_pivots_retained": True,
        "sprite_timelines_retained": True,
        "gray_forearm_definitions_retained_but_unreferenced": True,
        "blank_mask_ids": list(BLANK_SHAPE_IDS),
        "mouth_shape_2528_unchanged": True,
        "tags": len(check["tags"]),
        "shapes": len(check["shapes"]),
        "bitmaps": len(bitmaps),
        "duplicate_definition_ids": duplicates,
        "missing_character_references": missing,
        "in_game_rig_validated": False,
        "in_game_crash_validated": False,
        "visual_scope": "Reference glove artwork in isolated previews only; not an exact rig/animation validation.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("output", nargs="?", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--reference", type=Path, default=DEFAULT_REFERENCE)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="toji-reference-gloves-") as tmp:
        report = build(args.input, args.output, args.reference, Path(tmp))
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    summary = {key: value for key, value in report.items()
               if key not in {"assignments", "rotations_degrees", "bitmap_sizes"}}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
