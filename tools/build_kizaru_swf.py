#!/usr/bin/env python3
"""Construit `Gfx_TechnoNinja_Kizaru.swf` : le Gfx TechnoNinja de base
dans lequel les 40 pièces générées dans `KizaruVal/` (dessins du mod
Kizaru transposés par placement exact de sprites, textures
vectorisées — voir `tools/build_kizaru_val.py`) remplacent leurs
shapes d'origine.

Les pièces sont toutes réémises en DefineShape3 (type 32) pour
supporter l'alpha des couleurs issues des textures. Discipline :
seuls les tags des 40 shapes remplacées diffèrent du fichier de
base ; tous les autres tags sont recopiés octet pour octet. Le
fichier de base n'est jamais modifié.

Usage : python3 tools/build_kizaru_swf.py
"""

import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET_SWF = os.path.join(ROOT, "Gfx_TechnoNinja.swf")
VAL_DIR = os.path.join(ROOT, "KizaruVal")
OUT_SWF = os.path.join(ROOT, "Gfx_TechnoNinja_Kizaru.swf")
TW = 20.0


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def main():
    info = R.parse_swf(TARGET_SWF)
    body = info["body"]

    svg_files = {}
    parsed_svgs = {}
    for name in os.listdir(VAL_DIR):
        if name.endswith(".svg") and name[:-4].isdigit():
            cid = int(name[:-4])
            svg_files[cid] = os.path.join(VAL_DIR, name)
            parsed_svgs[cid] = R.parse_svg_shapes(svg_files[cid])

    for tcid in sorted(svg_files):
        if tcid not in info["shapes"]:
            print(f"Ignoré (absent du SWF de base) : {tcid}")

    new_contents = {}
    for tcid in sorted(svg_files):
        if tcid not in info["shapes"]:
            continue
        shape = info["shapes"][tcid]
        # DefineShape3 pour toutes les pièces : les couleurs issues
        # des textures vectorisées ont besoin du canal alpha.
        new_contents[tcid] = R.build_shape_content(
            tcid, shape["bounds"], 3,
            parsed_svgs[tcid], parsed_svgs[tcid][2], no_clip=True)
    print(f"{len(new_contents)} shapes encodées.")

    out = bytearray(body[:info["header_len"]])
    for tag in info["tags"]:
        new_content = None
        if tag["type"] in (2, 22, 32):
            br = R.BitReader(body, tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                new_content = new_contents[cid]
        if new_content is not None:
            out += encode_tag(32, new_content)
        else:
            out += tag["raw"]

    header = b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out))
    with open(OUT_SWF, "wb") as f:
        f.write(header)
        f.write(zlib.compress(bytes(out), 9))
    print(f"Écrit : {OUT_SWF} ({os.path.getsize(OUT_SWF)} octets)")

    # ------------------------------------------------------------------
    # Vérification : relecture, discipline des tags, géométrie encodée.
    # ------------------------------------------------------------------
    check = R.parse_swf(OUT_SWF)
    cbody = check["body"]
    assert len(check["tags"]) == len(info["tags"]), "nombre de tags différent"
    for tag in check["tags"]:
        if tag["type"] in (2, 22, 32):
            br = R.BitReader(cbody, tag["pos"])
            if br.u16() in new_contents:
                R.decode_shape_content(cbody, tag["pos"], tag["len"], tag["type"])
    diffs = 0
    for tag, otag in zip(check["tags"], info["tags"]):
        if tag["type"] != otag["type"] or tag["raw"] != otag["raw"]:
            diffs += 1
    assert diffs == len(new_contents), \
        f"{diffs} tags différents, {len(new_contents)} attendus"

    max_dev = 0.0
    for tcid in sorted(new_contents):
        shape = check["shapes"][tcid]
        _c, sbounds, sfills, slines, sruns = E.decode_shape(
            cbody, shape["tag"]["pos"], shape["tag"]["type"])
        assert all(f[0] != "bitmap" for f in sfills), \
            f"shape {tcid} : un remplissage bitmap subsiste"
        width, height, _g, paths = parsed_svgs[tcid]
        ob = info["shapes"][tcid]["bounds"]
        pivot = (-ob[0] / TW, -ob[2] / TW)
        expected = []
        for p in paths:
            for cont in p["contours"]:
                expected.append([(x - pivot[0], y - pivot[1])
                                 for poly in [R.sample_contour(cont)]
                                 for (x, y) in poly])
        got = []
        for f0, f1, ln, contours in sruns:
            for cont in contours:
                seglist = [s for s in cont if s[0] in ("L", "Q")]
                got.append(R.sample_contour(seglist, 16))
        assert len(got) == len(expected), \
            f"shape {tcid} : {len(got)} contours vs {len(expected)} attendus"
        for ge, ee in zip(got, expected):
            gx = [q[0] for q in ge]; gy = [q[1] for q in ge]
            ex = [q[0] for q in ee]; ey = [q[1] for q in ee]
            dev = max(abs(min(gx) - min(ex)), abs(max(gx) - max(ex)),
                      abs(min(gy) - min(ey)), abs(max(gy) - max(ey)))
            max_dev = max(max_dev, dev)
            ag = abs(R.signed_area(ge)); ae = abs(R.signed_area(ee))
            assert dev < 0.15 and abs(ag - ae) <= 0.03 * ae + 0.8 + 0.15 * ae ** 0.5, \
                f"shape {tcid} : contour écart bbox {dev:.2f}px / aire {ag:.1f} vs {ae:.1f}"
    print(f"Vérification OK : {diffs} shapes différentes, "
          f"aucun bitmap résiduel, écart max géométrie {max_dev:.3f} px.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
