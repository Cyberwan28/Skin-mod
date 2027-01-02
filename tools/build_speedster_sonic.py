#!/usr/bin/env python3
"""Construit `Gfx_Speedster_Sonic.swf` : `Gfx_Speedster.swf` (Thea, 4
variantes de skin) dans lequel la variante **GreekSpeedster** reçoit
l'art Sonic du mod « Sonic the Hedgehog V 1.5 » (bmod de LVLONE).

Le bmod remplace des caractères ENTiers : chaque export
`a_<Pièce>_SpeedRacer` du bmod (shape directe ou sprite avec matrices
internes propres) doit devenir le caractère affiché pour
`a_<Pièce>_GreekSpeedster`. La transplantation se fait au niveau
sous-arbre :

  1. les DefineShape/DefineSprite du bmod utilisés par les 55 pièces
     sont copiés octet pour octet dans le Gfx avec des cids neufs
     (références internes réécrites) ;
  2. chaque sprite grec exporté est réécrit : corps = un PlaceObject2
     du caractère transplanté (matrice identité, comme le sprite grec
     d'origine qui plaçait son art à l'identité) ;
  3. `a_HairR_GreekSpeedster` et `a_HairRBack_GreekSpeedster` (pièces
     de cheveux propres au skin grec, absentes de Mach 25) sont vidées
     pour ne pas mixer plumes grecques et quills Sonic — même logique
     que l'auteur du bmod qui vide `a_Hair_SpeedSnake` ;
  4. tout le reste (variantes SpeedSnake / DigiSpeed / SpeedRacer,
     exports, animations) est recopié octet pour octet.

Usage : python3 tools/build_speedster_sonic.py
"""

import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET_SWF = os.path.join(ROOT, "Gfx_Speedster.swf")
BMOD_SWF = os.path.join(ROOT, "Sonic The Hedgehog 1.5.bmod")
OUT_SWF = os.path.join(ROOT, "Gfx_Speedster_Sonic.swf")

SUFFIX_SRC = "_SpeedRacer"      # variante ciblée par le bmod (Mach 25)
SUFFIX_DST = "_GreekSpeedster"  # variante à habiller
EMPTY_PARTS = {"HairR", "HairRBack"}  # cheveux grecs sans équivalent Sonic


def exports_of(info):
    ex = {}
    for tag in info["tags"]:
        if tag["type"] in (76, 78):
            data = info["body"][tag["pos"]:tag["pos"] + tag["len"]]
            n = struct.unpack("<H", data[:2])[0]
            pos = 2
            for _ in range(n):
                cid = struct.unpack("<H", data[pos:pos + 2])[0]
                pos += 2
                end = data.index(b"\x00", pos)
                name = data[pos:end].decode("utf8", "replace")
                pos = end + 1
                ex.setdefault(name, []).append(cid)
    return ex


def sprite_placements(info, cid):
    """[(ref_cid, raw_placeobject_bytes)] des placements d'un DefineSprite."""
    body = info["body"]
    for tag in info["tags"]:
        if tag["type"] != 39:
            continue
        if struct.unpack("<H", body[tag["pos"]:tag["pos"] + 2])[0] != cid:
            continue
        d = body[tag["pos"]:tag["pos"] + tag["len"]]
        placed = []
        pos = 4
        while pos + 2 <= len(d):
            h = struct.unpack("<H", d[pos:pos + 2])[0]
            tc, tl = h >> 6, h & 0x3F
            hdr = 2
            if tl == 0x3F:
                if pos + 6 > len(d):
                    break
                tl = struct.unpack("<I", d[pos + 2:pos + 6])[0]
                hdr = 6
            if tc in (26, 27) and tl >= 3:
                c0 = pos + hdr
                flags = d[c0]
                if flags & 0x02:
                    ref = struct.unpack("<H", d[c0 + 3:c0 + 5])[0]
                    placed.append(ref)
            pos += hdr + tl
        return placed, tag
    return None, None


def character_kind(info, cid):
    if cid in info["shapes"]:
        return "shape"
    placement, _ = sprite_placements(info, cid)
    return "sprite" if placement is not None else None


def closure(info, cid, acc):
    """Sous-arbre de caractères dont dépend `cid` (lui-même inclus)."""
    if cid in acc:
        return
    acc.add(cid)
    if cid in info["shapes"]:
        return
    placed, _ = sprite_placements(info, cid)
    if placed is None:
        raise RuntimeError(f"cid bmod {cid} introuvable")
    for ref in placed:
        closure(info, ref, acc)


def rewrite_cid_of_shape(raw, new_cid):
    """DefineShape (types 2/22/32/83) : les 2 premiers octets = cid."""
    return struct.pack("<H", new_cid) + raw[2:]


def rewrite_sprite_body(raw_body, cid_map):
    """Corps d'un DefineSprite (après cid+frameCount) avec refs réécrites."""
    out = bytearray(raw_body[:4])  # cid + frameCount (cid corrigé par l'appelant)
    pos = 4
    while pos + 2 <= len(raw_body):
        h = struct.unpack("<H", raw_body[pos:pos + 2])[0]
        tc, tl = h >> 6, h & 0x3F
        hdr = 2
        if tl == 0x3F:
            if pos + 6 > len(raw_body):
                break
            tl = struct.unpack("<I", raw_body[pos + 2:pos + 6])[0]
            hdr = 6
        chunk = bytearray(raw_body[pos:pos + hdr + tl])
        if tc in (26, 27) and tl >= 3 and chunk[hdr] & 0x02:
            old = struct.unpack("<H", chunk[hdr + 3:hdr + 5])[0]
            if old in cid_map:
                chunk[hdr + 3:hdr + 5] = struct.pack("<H", cid_map[old])
        out += chunk
        pos += hdr + tl
    return bytes(out)


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def empty_sprite(cid):
    """DefineSprite sans aucun placement (n'affiche rien)."""
    return encode_tag(39, struct.pack("<HH", cid, 1)
                      + encode_tag(1, b"") + encode_tag(0, b""))


def wrapper_sprite(cid, char_cid):
    """DefineSprite qui affiche simplement `char_cid` (matrice identité)."""
    # PlaceObject2 : flags 0x06 (HasCharacter|HasMatrix), depth 1,
    # cid, matrice identité (1 octet : scale=0, rotate=0, nbits=0)
    place = encode_tag(26, bytes([0x06]) + struct.pack("<HH", 1, char_cid)
                       + b"\x00")
    return encode_tag(39, struct.pack("<HH", cid, 1)
                      + place + encode_tag(1, b"") + encode_tag(0, b""))


def main():
    gfx = R.parse_swf(TARGET_SWF)
    bmod = R.parse_swf(BMOD_SWF)
    print(f"Gfx : {len(gfx['shapes'])} shapes, {len(gfx['tags'])} tags "
          f"(sig {gfx['sig']!r})")
    print(f"bmod : {len(bmod['shapes'])} shapes, {len(bmod['tags'])} tags")

    ex_b = exports_of(bmod)
    ex_g = exports_of(gfx)

    src = {k[:-len(SUFFIX_SRC)]: v[0] for k, v in ex_b.items()
           if k.endswith(SUFFIX_SRC)}
    dst = {k[:-len(SUFFIX_DST)]: v[0] for k, v in ex_g.items()
           if k.endswith(SUFFIX_DST)}
    manquants = [k for k in src if k not in dst]
    if manquants:
        raise RuntimeError(f"pièces sans cible grecque : {manquants}")
    print(f"pièces à transplanter : {len(src)} (cibles grecques : {len(dst)})")

    # --- cids neufs, au-dessus de tout cid existant des deux fichiers ---
    used = set(gfx["shapes"]) | set(bmod["shapes"])

    def sprite_cids(info):
        out = set()
        for tag in info["tags"]:
            if tag["type"] == 39:
                out.add(struct.unpack("<H",
                        info["body"][tag["pos"]:tag["pos"] + 2])[0])
        return out

    used |= sprite_cids(gfx) | sprite_cids(bmod)
    next_cid = max(used) + 1

    # --- sous-arbres bmod à transplanter (53 pièces art) ---
    art_parts = {k: v for k, v in src.items() if k not in EMPTY_PARTS}
    deps = set()
    for name, cid in art_parts.items():
        closure(bmod, cid, deps)

    cid_map = {}
    for old in sorted(deps):
        cid_map[old] = next_cid
        next_cid += 1

    # tags bmod à réémettre, dans l'ordre du fichier (dépôts avant usages)
    new_tags = []
    bmod_body = bmod["body"]
    seen = set()
    for tag in bmod["tags"]:
        if tag["type"] in (2, 22, 32, 83):
            old = struct.unpack("<H", bmod_body[tag["pos"]:tag["pos"] + 2])[0]
            if old in cid_map and old not in seen:
                seen.add(old)
                raw = bmod_body[tag["pos"]:tag["pos"] + tag["len"]]
                new_tags.append((tag["type"],
                                 rewrite_cid_of_shape(raw, cid_map[old])))
    for tag in bmod["tags"]:
        if tag["type"] == 39:
            old = struct.unpack("<H", bmod_body[tag["pos"]:tag["pos"] + 2])[0]
            if old in cid_map and old not in seen:
                seen.add(old)
                body = rewrite_sprite_body(
                    bmod_body[tag["pos"]:tag["pos"] + tag["len"]], cid_map)
                body = struct.pack("<H", cid_map[old]) + body[2:]
                new_tags.append((39, body))
    if seen != set(cid_map):
        raise RuntimeError(f"cids bmod non réémis : {sorted(set(cid_map) - seen)}")

    # --- réécriture des sprites grecs exportés ---
    greek_sprite_tags = {}
    for tag in gfx["tags"]:
        if tag["type"] != 39:
            continue
        sid = struct.unpack("<H", gfx["body"][tag["pos"]:tag["pos"] + 2])[0]
        greek_sprite_tags[sid] = tag

    rewrites = {}   # cid grec -> nouveau corps (bytes du tag 39 complet)
    for name, char_cid in src.items():
        gcid = dst[name]
        tag = greek_sprite_tags.get(gcid)
        if tag is None:
            raise RuntimeError(f"l'export grec {name} (cid {gcid}) n'est pas un sprite")
        if name in EMPTY_PARTS:
            rewrites[gcid] = empty_sprite(gcid)
        else:
            rewrites[gcid] = wrapper_sprite(gcid, cid_map[src[name]])
    print(f"sprites grecs réécrits : {len(rewrites)} "
          f"({len(EMPTY_PARTS)} vidés, {len(rewrites) - len(EMPTY_PARTS)} transplantés)")

    # --- reconstruction du fichier ---
    # Les tags transplantés sont insérés AVANT le premier tag caractère
    # du fichier de base (et donc APRÈS FileAttributes/SetBackgroundColor/
    # DefineSceneAndFrameLabelData) : un SWF valide doit commencer par
    # FileAttributes, et tout caractère doit être défini avant usage.
    insert_idx = next((i for i, t in enumerate(gfx["tags"])
                       if t["type"] in (2, 22, 32, 83, 39)),
                      len(gfx["tags"]))
    out = bytearray(gfx["body"][:gfx["header_len"]])
    base_tags = gfx["tags"]
    for tag in base_tags[:insert_idx]:
        out += tag["raw"]
    for ttype, content in new_tags:
        out += encode_tag(ttype, content)
    for tag in base_tags[insert_idx:]:
        sid = None
        if tag["type"] == 39:
            sid = struct.unpack("<H", gfx["body"][tag["pos"]:tag["pos"] + 2])[0]
        if sid is not None and sid in rewrites:
            out += rewrites[sid]
        else:
            out += tag["raw"]

    if gfx["sig"] == b"CWS":
        header = b"CWS" + bytes([gfx["ver"]]) + struct.pack("<I", 8 + len(out))
        payload = zlib.compress(bytes(out), 9)
    else:
        header = b"FWS" + bytes([gfx["ver"]]) + struct.pack("<I", 8 + len(out))
        payload = bytes(out)
    with open(OUT_SWF, "wb") as f:
        f.write(header + payload)
    print(f"Écrit : {OUT_SWF} ({os.path.getsize(OUT_SWF)} octets)")

    # --- vérification ---
    check = R.parse_swf(OUT_SWF)
    assert check["tags"][0]["type"] == 69, \
        "FileAttributes doit rester le premier tag du fichier"
    assert not any(t["type"] in (2, 22, 32, 83, 39)
                   for t in check["tags"][:3]), \
        "des tags caractères sont restés avant l'entête"
    ex_c = exports_of(check)
    ok = 0
    for name, char_cid in src.items():
        key = name + SUFFIX_DST
        if key not in ex_c:
            raise RuntimeError(f"export grec perdu : {key}")
        placed, _ = sprite_placements(check, ex_c[key][0])
        if name in EMPTY_PARTS:
            assert placed == [], f"{key} devrait être vide"
        else:
            assert placed and placed[0] == cid_map[src[name]], \
                f"{key} ne pointe pas vers l'art transplanté"
        ok += 1
    print(f"Vérification OK : {ok} exports grecs rebranchés, "
          f"{len(check['tags'])} tags (base : {len(gfx['tags'])} + {len(new_tags)} transplantés)")


if __name__ == "__main__":
    main()
