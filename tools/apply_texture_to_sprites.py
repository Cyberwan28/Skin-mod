#!/usr/bin/env python3
"""Applique une texture bitmap (déjà présente dans le fichier) en
remplissage de toutes les shapes des sprites nommés, en reconstruisant
les shapes via build_shape_content (géométrie des contours conservée,
seul le remplissage change). Usage type : rendre rainbow les sigs
épée de Val (sprites Ninja restés solides dans le mod d'origine).

La texture (bid + type_byte) est empruntée à un sprite source du
même fichier (--texture-from-sprite), typiquement un sprite déjà
rainbow. Matrice bitmap : ajustée aux bornes de chaque shape.

Vérifie : décodage des shapes reconstruites, bornes identiques,
multiset de points de contours identique, autres shapes inchangées.
"""
import os
import struct
import sys
import zlib
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import transplant_shapes as T

TW = 20


def sprite_cids(info, name):
    nm = E.sprite_names(info["body"], info["tags"])
    inv = {v: k for k, v in nm.items()}
    if name not in inv:
        return []
    sid = inv[name]
    out, seen = [], set()
    for fr in T.all_placements(info["body"], info["tags"]).get(sid, []):
        for c, _m in fr.values():
            if c in info["shapes"] and c not in seen:
                seen.add(c)
                out.append(c)
    return out


def decode(info, cid):
    sh = info["shapes"][cid]
    return E.decode_shape(info["body"], sh["tag"]["pos"], sh["tag"]["type"])


def find_texture(info, sprite_name):
    """(type_byte, bid, (w_px, h_px)) empruntés au premier fill bitmap
    du sprite source."""
    for cid in sprite_cids(info, sprite_name):
        _c, _b, fills, _l, runs = decode(info, cid)
        stack = list(fills)
        for f0, f1, _ln, _ct in runs:
            for f in (f0, f1):
                if f is not None:
                    stack.append(f)
        for f in stack:
            if f[0] == "bitmap":
                type_byte, bid = f[1], f[2]
                return type_byte, bid, bitmap_dims(info, bid)
    raise ValueError(f"aucun fill bitmap dans {sprite_name}")


def bitmap_dims(info, bid):
    from PIL import Image
    import io
    for t in info["tags"]:
        if t["type"] in (6, 20, 21, 35, 36):
            b = struct.unpack_from("<H", info["body"], t["pos"])[0]
            if b == bid:
                if t["type"] in (20, 36):
                    pos = t["pos"] + 2
                    _fmt = info["body"][pos]
                    w, h = struct.unpack_from("<HH", info["body"], pos + 1)
                    return w, h
                data = info["body"][t["pos"] + 2:t["pos"] + t["len"]]
                return Image.open(io.BytesIO(data)).size
    raise ValueError(f"bid {bid} introuvable")


def contours_points(runs):
    pts = Counter()
    for _f0, _f1, _ln, contours in runs:
        for cont in contours:
            for seg in cont:
                if seg[0] == "L":
                    pts[(round(seg[1][0], 3), round(seg[1][1], 3))] += 1
                    pts[(round(seg[2][0], 3), round(seg[2][1], 3))] += 1
                elif seg[0] == "Q":
                    for p in seg[1:4]:
                        pts[(round(p[0], 3), round(p[1], 3))] += 1
    return pts


def build_textured(info, cid, type_byte, bid, tex_w, tex_h):
    sh = info["shapes"][cid]
    _c, _b, _fills, _l, runs = decode(info, cid)
    xmin, xmax, ymin, ymax = sh["bounds"]
    xmin_px, ymin_px = xmin / TW, ymin / TW
    width, height = (xmax - xmin) / TW, (ymax - ymin) / TW
    contours = []
    for _f0, _f1, _ln, cs in runs:
        for cont in cs:
            conv = []
            for seg in cont:
                if seg[0] == "L":
                    conv.append(("L",
                                 (seg[1][0] - xmin_px, seg[1][1] - ymin_px),
                                 (seg[2][0] - xmin_px, seg[2][1] - ymin_px)))
                elif seg[0] == "Q":
                    conv.append(("Q",
                                 (seg[1][0] - xmin_px, seg[1][1] - ymin_px),
                                 (seg[2][0] - xmin_px, seg[2][1] - ymin_px),
                                 (seg[3][0] - xmin_px, seg[3][1] - ymin_px)))
            if conv:
                contours.append(conv)
    sx = (xmax - xmin) / (tex_w * TW)
    sy = (ymax - ymin) / (tex_h * TW)
    mat = (sx, 0, 0, sy, xmin, ymin)
    svg_path = (width, height, {},
                [{"fill": "rainbow", "opacity": 1.0,
                  "transform": (1, 0, 0, 1, 0, 0), "contours": contours}])
    content = R.build_shape_content(
        cid, sh["bounds"], sh["shape_num"], svg_path, {},
        bitmap_fills={"rainbow": (type_byte, bid, mat)}, no_clip=True)
    return content, contours_points(runs)


def main(argv):
    if len(argv) < 4:
        print("usage: apply_texture_to_sprites.py IN OUT --sprites a,b "
              "--texture-from-sprite NAME")
        return 2
    in_p, out_p = argv[1], argv[2]
    sprites, tex_sprite = [], None
    i = 3
    while i < len(argv):
        if argv[i] == "--sprites":
            sprites = argv[i + 1].split(",")
            i += 2
        elif argv[i] == "--texture-from-sprite":
            tex_sprite = argv[i + 1]
            i += 2
        else:
            i += 1
    info = R.parse_swf(in_p)
    type_byte, bid, (tw, th) = find_texture(info, tex_sprite)
    print(f"texture empruntée à {tex_sprite} : bid={bid} type={type_byte:#x} {tw}x{th}")

    targets = []
    for name in sprites:
        cids = sprite_cids(info, name)
        print(f"  {name} : {len(cids)} shapes")
        targets += cids
    targets = sorted(set(targets))

    new_contents = {}
    for cid in targets:
        content, pts = build_textured(info, cid, type_byte, bid, tw, th)
        new_contents[cid] = (content, pts)

    out = bytearray(info["body"][:info["header_len"]])
    pos2cid = {sh["tag"]["pos"]: cid for cid, sh in info["shapes"].items()}
    for tag in info["tags"]:
        cid = pos2cid.get(tag["pos"])
        if cid is not None and cid in new_contents:
            out += T.encode_tag(tag["type"], new_contents[cid][0])
        else:
            out += tag["raw"]
    tmp = out_p + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out)))
        fh.write(zlib.compress(bytes(out), 9))

    check = R.parse_swf(tmp)
    assert len(check["tags"]) == len(info["tags"]), "nombre de tags différent"
    pos2cid_c = {sh["tag"]["pos"]: cid for cid, sh in check["shapes"].items()}
    bad = 0
    for cid, sh in info["shapes"].items():
        csh = check["shapes"].get(cid)
        if cid in new_contents:
            if csh is None or tuple(csh["bounds"]) != tuple(sh["bounds"]):
                bad += 1
                print(f"  shape {cid} : bornes différentes/absente")
                continue
            _c, _b, _f, _l, runs = E.decode_shape(
                check["body"], csh["tag"]["pos"], csh["tag"]["type"])
            if contours_points(runs) != new_contents[cid][1]:
                bad += 1
                print(f"  shape {cid} : points de contours différents")
        else:
            bc = info["body"][sh["tag"]["pos"]:sh["tag"]["pos"] + sh["tag"]["len"]]
            cc = check["body"][csh["tag"]["pos"]:csh["tag"]["pos"] + csh["tag"]["len"]]
            if bc != cc:
                bad += 1
                print(f"  shape {cid} : modifiée hors périmètre")
    assert bad == 0, f"{bad} problèmes de vérification"
    os.replace(tmp, out_p)
    print(f"Écrit : {out_p} ({os.path.getsize(out_p)} octets), "
          f"{len(new_contents)} shapes texturées.")
    print("Vérification OK : contours et bornes préservés.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
