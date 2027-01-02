#!/usr/bin/env python3
"""Construit `Bones_Speedster_Sonic.swf` et `SFX_Speedster_Sonic.swf` :
les fichiers de base Bones_Speedster.swf / SFX_Speedster.swf (sigs de la
famille de skins Speedster de Thea) dans lesquels l'art Sonic du mod
« Sonic the Hedgehog V 1.5 » (bmod LVLONE) remplace les FX Mach 25.

v4 : la liste des sprites remplacés vient du MANIFESTE du bmod (tag 77,
`swfs[<fichier>]["sprites"]`) — 54 noms pour Bones, 15 pour SFX — et
PAS de l'intersection des tables d'exports. C'est la cause du crash v3 :
le builder v3 transplantait aussi les exports S/M/L du bmod (situés aux
cids bmod 547/582/604, des sprites qui placent 546/581/603 = art d'
impact du fichier BONES base, résolution cross-fichier par cid) :
  - dans Bones alors que le manifeste ne les demande PAS (il ajoute des
    sprites aux cids 3/5/7 stock-dangling + collision d'exports définis
    avec le bmod) ;
  - dans SFX en remplaçant les sprites stock 3/5/7 par des arbres dont
    les refs 546/581/603 sont pendantes dans SFX (le jeu n'accepte pas).
v4 ne touche plus à S/M/L : Bones n'en a pas dans sa liste, et SFX garde
ses sprites stock 3/5/7 (le jeu résout les exports S/M/L par le bmod
lui-même, comme dans toutes les configs qui marchent). Chaque nom
restant (54 Bones, 12 SFX) : le caractère bmod correspondant (sous-arbre
complet : shapes + sprites internes) est copié dans le fichier de base
avec des cids neufs, et le sprite exporté par le fichier de base est
réécrit avec le contenu du sprite bmod (le cid EXPORTÉ du fichier de
base est conservé). Tout le reste est recopié octet pour octet.

Usage : python3 tools/build_speedster_sonic_sigs.py
"""

import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BMOD_SWF = os.path.join(ROOT, "Sonic The Hedgehog 1.5.bmod")
JOBS = [
    (os.path.join(ROOT, "Bones_Speedster.swf"),
     os.path.join(ROOT, "Bones_Speedster_Sonic.swf"),
     "Bones_Speedster.swf"),
    (os.path.join(ROOT, "SFX_Speedster.swf"),
     os.path.join(ROOT, "SFX_Speedster_Sonic.swf"),
     "SFX_Speedster.swf"),
]

# Les exports S/M/L ne doivent JAMAIS être transplantés : le manifeste
# du bmod les remplace au niveau du fichier SFX uniquement, via les
# exports DU BMOD (cids 547/582/604, arbres qui placent 546/581/603
# résolus cross-fichier dans Bones). Toutes les configs qui tournent
# laissent ces exports pendangs (Bones) ou stock (SFX) dans les fichiers.
NEVER_TOUCH = {"S", "M", "L"}


def manifest_sprites(info, swf_name):
    """Liste authoritaire des sprites remplacés pour `swf_name`,
    lue dans le manifeste JSON (tag 77) du bmod."""
    import json
    body = info["body"]
    for tag in info["tags"]:
        if tag["type"] == 77:
            d = body[tag["pos"]:tag["pos"] + tag["len"]].decode("utf8", "replace")
            man, _ = json.JSONDecoder().raw_decode(d)
            entry = man["swfs"].get(swf_name)
            if entry is None:
                raise RuntimeError(f"{swf_name} absent du manifeste bmod")
            return list(entry["sprites"])
    raise RuntimeError("manifeste tag 77 introuvable dans le bmod")


def sprite_cid_of(info):
    out = {}
    for tag in info["tags"]:
        if tag["type"] == 39:
            cid = struct.unpack("<H",
                                info["body"][tag["pos"]:tag["pos"] + 2])[0]
            out[cid] = tag
    return out


def char_kind(info, cid):
    if cid in info["shapes"]:
        return "shape"
    if cid in sprite_cid_of(info):
        return "sprite"
    return None


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def main():
    bmod = R.parse_swf(BMOD_SWF)
    ex_b = bmod and None
    from build_speedster_sonic import exports_of, sprite_placements, closure
    ex_b = exports_of(bmod)

    for src_path, out_path, man_name in JOBS:
        base = R.parse_swf(src_path)
        ex_k = exports_of(base)
        # liste authoritaire du manifeste, filtrée par les exports réels
        # du fichier de base, moins les exports S/M/L (jamais transplantés)
        man_list = manifest_sprites(bmod, man_name)
        common = [n for n in man_list if n in ex_k and n not in NEVER_TOUCH]
        missing = [n for n in man_list if n not in ex_k and n not in NEVER_TOUCH]
        if missing:
            raise RuntimeError(f"{man_name}: noms du manifeste absents de la "
                               f"base : {missing}")
        print(f"\n=== {os.path.basename(src_path)} : {len(ex_k)} exports, "
              f"{len(man_list)} au manifeste, {len(common)} à transplanter "
              f"(S/M/L exclus)")

        # cid le plus élevé des deux fichiers (shapes + sprites + tags cid)
        used = set(base["shapes"]) | set(bmod["shapes"])
        for info in (base, bmod):
            for cid in sprite_cid_of(info):
                used.add(cid)

        def base_cid_holders(info):
            out = set()
            for tag in info["tags"]:
                if tag["type"] in (75, 36, 21, 35, 87) and tag["len"] >= 2:
                    out.add(struct.unpack("<H",
                            info["body"][tag["pos"]:tag["pos"] + 2])[0])
            return out

        base_used = set(base["shapes"]) | set(sprite_cid_of(base)) | \
            base_cid_holders(base)
        next_cid = max(used) + 1

        # replacements : cid de base -> (type de tag, contenu remappé)
        replacements = {}
        extra_tags = []           # tags à ajouter (exports non définis en base)
        # subtrees : (cid racine bmod, cid base cible, remplace_un_sprite_base)
        subtrees = []

        def walk_deps(info, cid, deps, external):
            """Sous-arbre bmod ; les refs non définies dans le bmod sont
            externes (résolues par cid dans un autre fichier chargé)."""
            if cid in deps or cid in external:
                return
            if cid in info["shapes"]:
                deps.add(cid)
                return
            placed, _ = sprite_placements(info, cid)
            if placed is None:
                external.add(cid)
                return
            deps.add(cid)
            for ref in placed:
                walk_deps(info, ref, deps, external)

        for name in sorted(common):
            kcid = ex_k[name][0]
            bcid = ex_b[name][0]
            kind_k = char_kind(base, kcid)
            kind_b = char_kind(bmod, bcid)
            if kind_b != "sprite":
                raise RuntimeError(f"{name}: le bmod n'est pas un sprite "
                                   f"({kind_b})")
            if kind_k == "sprite":
                subtrees.append((bcid, kcid, True))
            elif kind_k is None:
                # v4 : on ne transpose PLUS les exports non définis (c'était
                # le crash v3 — S/M/L doivent rester gérés par le bmod).
                raise RuntimeError(f"{name}: export non défini dans la base "
                                   f"(cid {kcid}) — non géré en v4")
            else:
                raise RuntimeError(f"{name}: le caractère de base est une "
                                   f"shape (non géré)")

        # construit les cid_maps par sous-arbre puis émet les tags
        emitted_tags = []         # (type, content) à insérer avant les tags base
        root_contents = {}        # cid base -> contenu DefineSprite racine
        for bcid, forced_cid, replaces_base in subtrees:
            deps, external = set(), set()
            walk_deps(bmod, bcid, deps, external)
            if external:
                # v4 : les sous-arbres transplantés doivent être auto-
                # contenus. Une ref externe ici créerait un placement
                # pendant dans le fichier produit = crash du jeu.
                raise RuntimeError(
                    f"sous-arbre bmod cid {bcid}: refs externes non "
                    f"résolubles dans ce fichier : {sorted(external)}")
            cid_map = {}
            for old in sorted(deps):
                cid_map[old] = forced_cid if old == bcid else next_cid
                next_cid += 1
            seen = set()
            body_b = bmod["body"]
            for tag in bmod["tags"]:
                if tag["type"] in (2, 22, 32, 83):
                    old = struct.unpack(
                        "<H", body_b[tag["pos"]:tag["pos"] + 2])[0]
                    if old in cid_map and old not in seen:
                        seen.add(old)
                        raw = body_b[tag["pos"]:tag["pos"] + tag["len"]]
                        emitted_tags.append(
                            (tag["type"],
                             struct.pack("<H", cid_map[old]) + raw[2:]))
            for tag in bmod["tags"]:
                if tag["type"] == 39:
                    old = struct.unpack(
                        "<H", body_b[tag["pos"]:tag["pos"] + 2])[0]
                    if old in cid_map and old not in seen:
                        seen.add(old)
                        raw = body_b[tag["pos"]:tag["pos"] + tag["len"]]
                        body = bytearray(raw)
                        body[0:2] = struct.pack("<H", cid_map[old])
                        # réécrit les refs internes
                        out_body = bytearray(body[:4])
                        pos = 4
                        while pos + 2 <= len(body):
                            h = struct.unpack("<H", body[pos:pos + 2])[0]
                            tc, tl = h >> 6, h & 0x3F
                            hdr = 2
                            if tl == 0x3F:
                                if pos + 6 > len(body):
                                    break
                                tl = struct.unpack(
                                    "<I", body[pos + 2:pos + 6])[0]
                                hdr = 6
                            chunk = bytearray(body[pos:pos + hdr + tl])
                            if tc in (26, 27) and tl >= 3 and chunk[hdr] & 0x02:
                                ref = struct.unpack(
                                    "<H", chunk[hdr + 3:hdr + 5])[0]
                                if ref in cid_map:
                                    chunk[hdr + 3:hdr + 5] = struct.pack(
                                        "<H", cid_map[ref])
                            out_body += chunk
                            pos += hdr + tl
                        content = bytes(out_body)
                        if old == bcid:
                            if replaces_base:
                                root_contents[cid_map[old]] = content
                            else:
                                emitted_tags.append((39, content))
                        else:
                            emitted_tags.append((39, content))
            if seen != set(cid_map):
                raise RuntimeError(f"cids bmod non réémis pour {bcid}: "
                                   f"{sorted(set(cid_map) - seen)}")

        # remplace les sprites de base
        # Les tags transplantés sont insérés APRÈS les tags d'entête
        # (FileAttributes d'abord !) et avant le premier tag caractère.
        insert_idx = next((i for i, t in enumerate(base["tags"])
                           if t["type"] in (2, 22, 32, 83, 39)),
                          len(base["tags"]))
        n_rep = 0
        out = bytearray(base["body"][:base["header_len"]])
        for tag in base["tags"][:insert_idx]:
            out += tag["raw"]
        for ttype, content in emitted_tags:
            out += encode_tag(ttype, content)
        sprite_tags = sprite_cid_of(base)
        for tag in base["tags"][insert_idx:]:
            replaced = False
            if tag["type"] == 39:
                cid = struct.unpack(
                    "<H", base["body"][tag["pos"]:tag["pos"] + 2])[0]
                if cid in root_contents:
                    out += encode_tag(39, root_contents[cid])
                    replaced = True
                    n_rep += 1
            if not replaced:
                out += tag["raw"]

        if base["sig"] == b"CWS":
            header = b"CWS" + bytes([base["ver"]]) + \
                struct.pack("<I", 8 + len(out))
            payload = zlib.compress(bytes(out), 9)
        else:
            header = b"FWS" + bytes([base["ver"]]) + \
                struct.pack("<I", 8 + len(out))
            payload = bytes(out)
        with open(out_path, "wb") as f:
            f.write(header + payload)
        print(f"Écrit : {out_path} ({os.path.getsize(out_path)} octets, "
              f"{n_rep} sprites remplacés, "
              f"{len(emitted_tags)} tags transplantés)")

        # vérification : chaque nom transplanté pointe vers le nouvel art
        check = R.parse_swf(out_path)
        assert check["tags"][0]["type"] == 69, \
            "FileAttributes doit rester le premier tag du fichier"

        # vérification v4 : AUCUNE ref pendante dans le fichier produit
        # (placements top-level et intra-sprites vs cids définis)
        body_c = check["body"]
        defined = set()
        for t in check["tags"]:
            if t["type"] in (2, 22, 32, 83, 39, 6, 7, 10, 11, 14, 20, 21,
                             35, 36, 37, 46, 62, 75, 84, 87, 90, 91):
                defined.add(struct.unpack(
                    "<H", body_c[t["pos"]:t["pos"] + 2])[0])
        dangling = []

        def scan(stream, where):
            pos = 0
            while pos + 2 <= len(stream):
                h = struct.unpack("<H", stream[pos:pos + 2])[0]
                tc, tl = h >> 6, h & 0x3F
                hdr = 2
                if tl == 0x3F:
                    if pos + 6 > len(stream):
                        break
                    tl = struct.unpack("<I", stream[pos + 2:pos + 6])[0]
                    hdr = 6
                if tc in (26, 27, 70) and tl >= 5:
                    flags = stream[pos + hdr]
                    if flags & 0x02:
                        ref = struct.unpack(
                            "<H", stream[pos + hdr + 3:pos + hdr + 5])[0]
                        if ref not in defined:
                            dangling.append((where, tc, ref))
                pos += hdr + tl

        scan(body_c[check["header_len"]:], "top")
        for t in check["tags"]:
            if t["type"] == 39:
                sid = struct.unpack("<H", body_c[t["pos"]:t["pos"] + 2])[0]
                scan(body_c[t["pos"] + 4:t["pos"] + t["len"]], f"sprite{sid}")
        if dangling:
            raise RuntimeError(f"refs pendant dans {out_path}: "
                               f"{dangling[:10]}")
        print(f"  refs pendant: 0 ({len(defined)} cids définis)")

        ex_c = None
        from build_speedster_sonic import exports_of as _e
        ex_c = _e(check)
        ok = 0
        for name in common:
            kcid = ex_k[name][0]
            if kcid not in sprite_tags:
                # export ajouté (L/M/S de Bones) : vérifie que le sprite
                # existe maintenant dans le fichier produit
                assert kcid in sprite_cid_of(check), f"{name} absent du produit"
                ok += 1
                continue
            tag = sprite_tags[kcid]
            old_raw = tag["raw"]
            new_tag = sprite_cid_of(check)[kcid]
            if new_tag["raw"] == old_raw and char_kind(base, kcid) == "sprite":
                raise RuntimeError(f"{name}: contenu inchangé ?!")
            ok += 1
        print(f"Vérification OK : {ok} exports rebranchés "
              f"({len(check['tags'])} tags)")


if __name__ == "__main__":
    main()
