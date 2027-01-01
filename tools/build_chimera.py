#!/usr/bin/env python3
"""Construit `Gfx_TechnoNinja_Chimera.swf` : le Gfx TechnoNinja de base
(Val) dans lequel les 76 pièces du mod « Chimera val » remplacent les
pièces du skin TechnoNinja.

Le SWF embarque les 16 skins de Val : chaque pièce est exportée sous
`a_<Pièce>_<Skin>` (78 exports par skin). Les DefineSprite TechNinja et
Chimera d'une même pièce partagent la MÊME matrice de placement
(squelette identique, vérifié 78/78) : la correspondance correcte est
donc l'ÉGALITÉ DE NOM — `a_X_TechNinja` (slot) reçoit l'art de
`a_X_Chimera` (source). Les 78 exports donnent 76 slots uniques
(Forearm/Large et Fists01/Large partagent leur slot) -> 76 arts.

Chaque art est réémis en DefineShape3 avec SON canvas FFDec d'origine
(coin = translate du <g>) : c'est ce qui reproduit l'affichage du
fichier Chimera original, les matrices de placement étant identiques.
Aligner le coin de l'art sur le coin du slot décalait toutes les pièces
aux dimensions différentes (yeux ~7 px = « tête décalée », griffes
~17 px = gants dégueulasses).

S'ajoutent :
  - IDENTITY : les cids « engine » éponymes (bounds art == bounds slot,
    Δ=0 vérifié ; les sprites a_*_Chimera placent ces mêmes cids) ;
  - EXTRAS : 8 variants de gants placés à matrice identité comme leur
    slot jumeau -> même art, même canvas.

Tous les autres tags du SWF de base sont recopiés octet pour octet.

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
#
# Deux familles de cids coexistent dans le Gfx :
#  - les cids "sprites" (80 pièces placées par les DefineSprite, exportés
#    dans TechnoNinja/) : c'est ce que le moteur affiche pour le corps ;
#  - les cids "engine" (variantes/poses, dont 36 poses de griffes) que le
#    moteur utilise aussi : le mod Chimera original remplace CETTE famille,
#    et chaque SVG source correspond EXACTEMENT (bounds+pivot) au cid
#    éponyme du SWF de base. Ne pas les remplacer laisse des pièces stock
#    (mitaines blanches capturées en jeu).
#
# 1) identité : cid Chimera -> même cid TechnoNinja (76 pièces, exact)
# 2) MAP : cids "sprites" -> art Chimera par géométrie (vérifié captures)
# 3) EXTRAS : variants de gants utilisés par le moteur (liste Toji v4.5)

IDENTITY = {
    47: 47, 94: 94, 141: 141, 175: 175,
    207: 207, 239: 239, 271: 271, 303: 303,
    335: 335, 367: 367, 399: 399, 431: 431, 463: 463, 494: 494,
    524: 524, 557: 557, 589: 589, 607: 607, 639: 639,
    671: 671, 703: 703, 735: 735, 767: 767, 799: 799, 831: 831,
    849: 849, 865: 865, 883: 883, 901: 901, 916: 916, 918: 918, 946: 946,
    978: 978, 1009: 1009,
    1037: 1037, 1065: 1065, 1093: 1093,
    1121: 1121, 1149: 1149, 1177: 1177,
    1238: 1238, 1270: 1270, 1302: 1302, 1334: 1334, 1366: 1366,
    1398: 1398, 1430: 1430, 1462: 1462, 1494: 1494, 1526: 1526,
    1558: 1558, 1590: 1590, 1622: 1622, 1654: 1654, 1686: 1686,
    1718: 1718, 1750: 1750, 1782: 1782, 1814: 1814, 1846: 1846,
    1878: 1878, 1920: 1920, 1960: 1960, 2001: 2001, 2058: 2058,
    2090: 2090, 2122: 2122, 2154: 2154, 2186: 2186, 2218: 2218,
    2250: 2250, 2282: 2282, 2314: 2314, 2346: 2346, 2378: 2378,
    2422: 2422,
}

# slot TechnoNinja (cible) -> art Chimera (source) : CALCULÉ par nom de pièce.
# Le SWF embarque les 16 skins de Val avec des exports `a_<Pièce>_<Skin>` ;
# les DefineSprite TechNinja et Chimera de la même pièce utilisent la MÊME
# matrice de placement (squelette identique, vérifié 78/78). La
# correspondance correcte est donc l'égalité de NOM : a_X_TechNinja (slot)
# reçoit l'art de a_X_Chimera (source). Les 78 exports donnent 76 slots
# uniques (Forearm/Large et Fists01/Large partagent leur slot) -> 76 arts.
#
# L'art est replacé à SON PROPRE pivot (canvas FFDec du Chimera original) :
# avec des matrices de placement identiques, c'est la seule position qui
# reproduit l'affichage du fichier Chimera d'origine. Aligner le coin de
# l'art sur le coin du slot décalait les pièces aux dimensions différentes
# (yeux ~7 px = tête décalée, griffes ~17 px = gants dégueulasses).

def _resolve_name_map(info):
    """Résout les exports par nom et retourne {slot_TechNinja: cid_Chimera}."""
    import struct as _struct
    body = info["body"]

    exports = {}
    for tag in info["tags"]:
        if tag["type"] in (76, 78):
            data = body[tag["pos"]:tag["pos"] + tag["len"]]
            n = _struct.unpack("<H", data[:2])[0]
            pos = 2
            for _ in range(n):
                cid = _struct.unpack("<H", data[pos:pos + 2])[0]
                pos += 2
                end = data.index(b"\x00", pos)
                name = data[pos:end].decode("utf8", "replace")
                pos = end + 1
                exports.setdefault(name, []).append(cid)

    # sprite -> refs placées (PlaceObject2/3 avec HasCharacter)
    sprites = {}
    for tag in info["tags"]:
        if tag["type"] != 39:
            continue
        d = body[tag["pos"]:tag["pos"] + tag["len"]]
        sid = _struct.unpack("<H", d[:2])[0]
        refs = []
        pos = 4
        while pos + 2 <= len(d):
            h = _struct.unpack("<H", d[pos:pos + 2])[0]
            tc, tl = h >> 6, h & 0x3F
            hdr = 2
            if tl == 0x3F:
                if pos + 6 > len(d):
                    break
                tl = _struct.unpack("<I", d[pos + 2:pos + 6])[0]
                hdr = 6
            if tc in (26, 27) and tl >= 3:
                flags = d[pos + hdr]
                if flags & 0x02:
                    refs.append(_struct.unpack("<H", d[pos + hdr + 3:pos + hdr + 5])[0])
            pos += hdr + tl
        sprites[sid] = refs

    def leaves(cid, depth=0):
        if cid in info["shapes"]:
            return [cid]
        if cid in sprites and depth < 6:
            out = []
            for r in sprites[cid]:
                out += leaves(r, depth + 1)
            return out
        return []

    tech = {k[:-10]: v[0] for k, v in exports.items() if k.endswith("_TechNinja")}
    chim = {k[:-8]: v[0] for k, v in exports.items() if k.endswith("_Chimera")}
    mapping = {}
    for name, exp in tech.items():
        if name not in chim:
            continue
        slots = set(leaves(exp))
        arts = set(leaves(chim[name]))
        if len(slots) == 1 and len(arts) == 1:
            mapping[slots.pop()] = arts.pop()
        else:
            raise RuntimeError(f"résolution ambiguë pour {name}: slots={slots} arts={arts}")
    return mapping

NAME_MAP = None  # calculé dans main()

# variants de gants utilisés par le moteur (liste Toji v4.5, prouvée en jeu) :
# chaque variant est placé par un sprite dédié à matrice IDENTITÉ, comme le
# sprite de son slot jumeau -> il doit afficher le MÊME art que ce jumeau,
# au même canvas (résolu au build : variant -> art du jumeau).
EXTRAS = {
    1222: 1208,                    # jumeau de 1208 (Open09)
    1530: 1528, 1532: 1528, 1534: 1528,   # jumeaux de 1528 (Open04c)
    2042: 2028, 2046: 2028,        # jumeaux de 2028 (FistsAwayReversed)
    2074: 2060, 2078: 2060,        # jumeaux de 2060 (FistsAway)
}


def _svg_canvas_twips(src):
    """Lit width/height + translate du premier <g> du SVG -> (xmin,xmax,ymin,ymax) twips."""
    import re as _re
    head = open(src).read(600)
    w = float(_re.search(r'width="?([\d.]+)', head).group(1))
    h = float(_re.search(r'height="?([\d.]+)', head).group(1))
    m = _re.search(r'matrix\(1\.0, 0\.0, 0\.0, 1\.0, ([-\d.]+), ([-\d.]+)\)', head)
    if not m:
        raise ValueError(f"translate du <g> introuvable dans {src}")
    tx, ty = float(m.group(1)), float(m.group(2))
    return (int(round(-tx * 20)), int(round((-tx + w) * 20)),
            int(round(-ty * 20)), int(round((-ty + h) * 20)))


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def main():
    info = R.parse_swf(TARGET_SWF)
    body = info["body"]

    name_map = _resolve_name_map(info)
    print(f"Mapping par nom : {len(name_map)} pièces "
          f"({len(set(name_map.values()))} arts distincts).")
    manquants = [a for a in set(name_map.values())
                 if not os.path.exists(os.path.join(SRC_DIR, f"{a}.svg"))]
    if manquants:
        raise RuntimeError(f"SVG sources manquants : {sorted(manquants)}")

    final = {}
    canvas = {}              # tcid -> bounds d'encodage (None = bounds du slot)
    for tcid, scid in sorted(name_map.items()):
        src = os.path.join(SRC_DIR, f"{scid}.svg")
        final[tcid] = scid
        # Pieces du mapping par nom : canvas = celui de l'art Chimera
        # (placement absolu, identique au fichier Chimera original).
        canvas[tcid] = _svg_canvas_twips(src)
    for variant, twin in EXTRAS.items():
        art = name_map[twin]
        final[variant] = art
        canvas[variant] = _svg_canvas_twips(os.path.join(SRC_DIR, f"{art}.svg"))
    final.update(IDENTITY)   # identite (bounds art == bounds slot, verifie Δ=0)

    parsed = {}
    for tcid, scid in sorted(final.items()):
        src = os.path.join(SRC_DIR, f"{scid}.svg")
        if tcid not in info["shapes"]:
            print(f"Ignoré (slot {tcid} absent du SWF de base)")
            continue
        if not os.path.exists(src):
            print(f"Manquant : {src}")
            continue
        parsed[tcid] = R.parse_svg_shapes(src)
        if tcid not in canvas:
            canvas[tcid] = None

    new_contents = {}
    for tcid in sorted(parsed):
        shape = info["shapes"][tcid]
        # DefineShape3 pour toutes les pièces : support du canal alpha
        # (au moins un SVG source utilise fill-opacity).
        bounds = canvas[tcid] if canvas[tcid] is not None else shape["bounds"]
        new_contents[tcid] = R.build_shape_content(
            tcid, bounds, 3,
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
