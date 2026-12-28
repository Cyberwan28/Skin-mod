#!/usr/bin/env python3
"""Construit `Gfx_TechnoNinja_Kizaru.swf` : le Gfx TechnoNinja de base
dans lequel les 40 pièces générées dans `KizaruVal/` (dessins du mod
Kizaru transposés par placement exact de sprites, voir
`tools/build_kizaru_val.py`) remplacent leurs shapes d'origine.

Les 33 pièces texturées sont reconstruites comme silhouettes remplies
de bitmaps : chaque texture source est réémise en DefineBitsLossless2
(corps recopié tel quel depuis le SWF source) sous un nouvel
identifiant libre, juste avant la shape qui l'utilise, et la matrice
du fill bitmap est celle transposée dans `KizaruVal/bitmaps.json`.

Discipline : seuls les tags des 40 shapes remplacées diffèrent du
fichier de base, plus les 33 tags bitmap ajoutés ; tous les autres
tags sont recopiés octet pour octet. Le fichier de base n'est jamais
modifié.

Usage : python3 tools/build_kizaru_swf.py
"""

import json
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
    for name in os.listdir(VAL_DIR):
        if name.endswith(".svg") and name[:-4].isdigit():
            svg_files[int(name[:-4])] = os.path.join(VAL_DIR, name)

    with open(os.path.join(VAL_DIR, "bitmaps.json")) as f:
        manifest = json.load(f)

    # Identifiants de caractères déjà utilisés dans le fichier de base.
    used_ids = set()
    for tag in info["tags"]:
        if tag["type"] in (2, 6, 20, 22, 32, 36, 39, 46, 75, 83):
            br = R.BitReader(body, tag["pos"])
            used_ids.add(br.u16())
    next_id = max(used_ids) + 1

    # Nettoyage des corps bitmap bruts (données du tag source).
    bitmap_tags = {}   # nouveau bid -> contenu du tag DefineBitsLossless2
    shape_bitmap = {}  # tcid -> (type_byte, nouveau bid, matrice linéaire)
    parsed_svgs = {}
    for tcid in sorted(svg_files):
        with open(svg_files[tcid]) as f:
            text = f.read()
        parsed_svgs[tcid] = R.parse_svg_shapes(svg_files[tcid])
        ent = manifest.get(str(tcid))
        if ent is None:
            assert "#ff00ff" not in text, \
                f"{tcid}.svg : magenta sans entrée bitmaps.json"
            continue
        new_bid = next_id
        next_id += 1
        data = open(os.path.join(VAL_DIR, ent["data"]), "rb").read()
        bitmap_tags[new_bid] = struct.pack("<H", new_bid) + data
        sx, sy, r0, r1, tx, ty = ent["matrix"]
        mat6 = (sx, r0, r1, sy, int(round(tx)), int(round(ty)))
        shape_bitmap[tcid] = (0x40, new_bid, mat6)

    for tcid, path in sorted(svg_files.items()):
        if tcid not in info["shapes"]:
            print(f"Ignoré (absent du SWF de base) : {tcid}")

    new_contents = {}
    for tcid in sorted(svg_files):
        if tcid not in info["shapes"]:
            continue
        shape = info["shapes"][tcid]
        bf = None
        if tcid in shape_bitmap:
            bf = {"#ff00ff": shape_bitmap[tcid]}
        new_contents[tcid] = R.build_shape_content(
            tcid, shape["bounds"], shape["shape_num"],
            parsed_svgs[tcid], parsed_svgs[tcid][2], bitmap_fills=bf,
            no_clip=True)
    print(f"{len(new_contents)} shapes encodées, {len(bitmap_tags)} bitmaps.")

    # Reconstruction : tags bitmap insérés juste avant la shape utilisatrice.
    emitted = set()
    out = bytearray(body[:info["header_len"]])
    for tag in info["tags"]:
        new_content = None
        if tag["type"] in (2, 22, 32):
            br = R.BitReader(body, tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                new_content = new_contents[cid]
                if cid in shape_bitmap:
                    bid = shape_bitmap[cid][1]
                    if bid not in emitted:
                        out += encode_tag(36, bitmap_tags[bid])
                        emitted.add(bid)
        if new_content is not None:
            out += encode_tag(tag["type"], new_content)
        else:
            out += tag["raw"]
    assert emitted == set(bitmap_tags), "bitmaps non émis"

    header = b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out))
    with open(OUT_SWF, "wb") as f:
        f.write(header)
        f.write(zlib.compress(bytes(out), 9))
    print(f"Écrit : {OUT_SWF} ({os.path.getsize(OUT_SWF)} octets)")

    # ------------------------------------------------------------------
    # Vérification : relecture, discipline des tags, géométrie encodée
    # et matrices bitmap/nullité des textures par rapport au manifest.
    # ------------------------------------------------------------------
    check = R.parse_swf(OUT_SWF)
    cbody = check["body"]
    assert len(check["tags"]) == len(info["tags"]) + len(bitmap_tags), \
        "nombre de tags inattendu"
    orig_by_type_pos = [t for t in info["tags"]]
    diffs = 0
    bitmaps2 = E.parse_bitmaps(cbody, check["tags"])
    for tag in check["tags"]:
        if tag["type"] in (2, 22, 32):
            br = R.BitReader(cbody, tag["pos"])
            if br.u16() in new_contents:
                R.decode_shape_content(cbody, tag["pos"], tag["len"], tag["type"])
    # Comparaison tag à tag (hors bitmaps ajoutés) : seuls les 40 shapes diffèrent.
    oi = 0
    for tag in check["tags"]:
        if tag["type"] == 36:
            continue
        otag = orig_by_type_pos[oi]
        oi += 1
        assert tag["type"] == otag["type"]
        if tag["raw"] != otag["raw"]:
            diffs += 1
    assert diffs == len(new_contents), f"{diffs} tags shapes différents attendus {len(new_contents)}"

    max_dev = 0.0
    nbitmap_checked = 0
    for tcid in sorted(new_contents):
        shape = check["shapes"][tcid]
        _c, sbounds, sfills, slines, sruns = E.decode_shape(
            cbody, shape["tag"]["pos"], shape["tag"]["type"])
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
            assert dev < 0.15 and abs(ag - ae) <= 0.02 * max(ae, 1.0), \
                f"shape {tcid} : contour écart bbox {dev:.2f}px / aire {ag:.1f} vs {ae:.1f}"
        if tcid in shape_bitmap:
            ent = manifest[str(tcid)]
            _tb, new_bid, _m = shape_bitmap[tcid]
            img = bitmaps2[new_bid]
            assert (img.width, img.height) == (ent["w"], ent["h"]), \
                f"shape {tcid} : bitmap {img.width}x{img.height} != {ent['w']}x{ent['h']}"
            bfills = [f for f in sfills if f[0] == "bitmap"]
            assert len(bfills) == 1 and bfills[0][2] == new_bid, \
                f"shape {tcid} : fill bitmap inattendu {bfills}"
            m_enc = bfills[0][3]
            m_exp = ent["matrix"]
            assert abs(m_enc[0] - m_exp[0]) < 1e-3 and abs(m_enc[1] - m_exp[1]) < 1e-3 \
                and abs(m_enc[2] - m_exp[2]) < 1e-3 and abs(m_enc[3] - m_exp[3]) < 1e-3 \
                and abs(m_enc[4] - m_exp[4]) <= 1 and abs(m_enc[5] - m_exp[5]) <= 1, \
                f"shape {tcid} : matrice {m_enc} != attendue {m_exp}"
            nbitmap_checked += 1
    print(f"Vérification OK : {diffs} shapes différentes, "
          f"{nbitmap_checked} bitmaps vérifiés, écart max géométrie {max_dev:.3f} px.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
