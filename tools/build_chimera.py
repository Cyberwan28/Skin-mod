#!/usr/bin/env python3
"""Construit `Gfx_TechnoNinja_Chimera.swf` : le Gfx TechnoNinja de base
(Val) dans lequel les 76 pièces du mod « Chimera val » remplacent leurs
shapes d'origine.

Le mod source n'est disponible que sous forme de SVG exportés FFDec
(`Chimera val/`, cids du SWF Chimera d'origine). Le SWF Chimera n'étant
pas fourni, la correspondance source -> slot TechnoNinja a été établie
par géométrie (pivot + dimensions) puis vérifiée visuellement pose par
pose (rendus) et par empreintes de fills (nombre de paths / couleurs) :

  - bloc griffes 1238..2422 (36 poses) -> gants 1240..2380 + 1208,
    appariement séquentiel ordre pour ordre (vérifié 36/36) ;
  - yeux : 1037->1151, 1065->1039, 1093->1067, 1121->1095, 1149->1123,
    1177->1011 (empreintes paths/fills) ;
  - tibias : ordre séquentiel 335..494 -> 305..465 ;
  - le reste : pivot source = pivot cible (Δ < 8 px).

Chaque pièce est réémise en DefineShape3 (canal alpha, comme Kizaru),
alignée sur le pivot du slot cible ; tous les autres tags du SWF de base
sont recopiés octet pour octet. Le fichier de base n'est jamais modifié.

Usage : python3 tools/build_chimera.py
"""

import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET_SWF = os.path.join(ROOT, "Gfx_TechnoNinja.swf")
SRC_DIR = os.path.join(ROOT, "Chimera val")
OUT_SWF = os.path.join(ROOT, "Gfx_TechnoNinja_Chimera.swf")

# slot TechnoNinja (cible) -> cid Chimera (source)
MAP = {
    # épées
    1: 47, 49: 141, 96: 94,
    # mâchoire
    149: 175,
    # avant-bras / poignets nus
    177: 207, 209: 239, 241: 271, 273: 303,
    # tibias (ordre séquentiel)
    305: 335, 337: 367, 369: 399, 401: 431, 433: 463, 465: 494,
    # cuisse
    527: 557,
    # pieds
    559: 589, 609: 607, 2485: 639,
    # torse 2 (capuche / dos)
    641: 671, 673: 703,
    # torse 1
    705: 735, 737: 767,
    # épaule / bras
    769: 799, 801: 831,
    # bouches
    833: 849, 851: 865, 867: 883, 885: 901, 903: 916, 918: 918, 931: 946,
    # cheveux (arrière / devant)
    948: 978, 980: 1009,
    # yeux
    1011: 1177, 1039: 1065, 1067: 1093,
    1095: 1121, 1123: 1149, 1151: 1037,
    # griffes (36 poses, ordre séquentiel vérifié)
    1240: 1238, 1272: 1270, 1304: 1302, 1336: 1334, 1368: 1366,
    1400: 1398, 1432: 1430, 1464: 1462, 1496: 1494, 1528: 1526,
    1560: 1558, 1592: 1590, 1624: 1622, 1656: 1654, 1688: 1686,
    1720: 1718, 1752: 1750, 1784: 1782, 1816: 1814, 1848: 1846,
    1880: 1878, 1922: 1920, 1962: 1960, 2028: 2001, 2060: 2058,
    2092: 2090, 2124: 2122, 2156: 2154, 2188: 2186, 2220: 2218,
    2252: 2250, 2284: 2282, 2316: 2314, 2348: 2346, 2380: 2378,
    1208: 2422,
    # hanches + queue (slot waist ; 2547 n'existe pas dans ce SWF)
    496: 524,
}


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def main():
    info = R.parse_swf(TARGET_SWF)
    body = info["body"]

    parsed = {}
    for tcid, scid in sorted(MAP.items()):
        src = os.path.join(SRC_DIR, f"{scid}.svg")
        if tcid not in info["shapes"]:
            print(f"Ignoré (slot {tcid} absent du SWF de base)")
            continue
        if not os.path.exists(src):
            print(f"Manquant : {src}")
            continue
        parsed[tcid] = R.parse_svg_shapes(src)

    new_contents = {}
    for tcid in sorted(parsed):
        shape = info["shapes"][tcid]
        # DefineShape3 pour toutes les pièces : support du canal alpha
        # (au moins un SVG source utilise fill-opacity).
        new_contents[tcid] = R.build_shape_content(
            tcid, shape["bounds"], 3,
            parsed[tcid], parsed[tcid][2])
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
    print(f"Vérification OK : {len(check['tags'])} tags, "
          f"{diffs} remplacés, structure inchangée.")


if __name__ == "__main__":
    main()
