#!/usr/bin/env python3
"""Adapte la palette de sprites nommés d'un SWF déjà adapté aux mods,
en patchant uniquement les octets de couleur des fills (géométrie,
frames, depths et matrices intacts ; alpha préservée).

Modes :
  --from MODDED.swf : palette cible = couleurs du sprite de même nom
                      dans MODDED (mapping par rang de luminance).
  --ramp #hex,#hex  : palette cible = rampe donnée (mapping par rang
                      de luminance sur la rampe triée par luminance).

Vérifie : géométrie inchangée sur les shapes patchées, toutes les
autres shapes byte-identiques, nombre de tags inchangé.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import transplant_shapes as T
import recolor_sprite as RS


def luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def sprite_shape_ids(info, name):
    names = E.sprite_names(info["body"], info["tags"])
    inv = {v: k for k, v in names.items()}
    if name not in inv:
        return None, []
    sid = inv[name]
    cids = []
    seen = set()
    for fr in T.all_placements(info["body"], info["tags"]).get(sid, []):
        for c, _m in fr.values():
            if c in info["shapes"] and c not in seen:
                seen.add(c)
                cids.append(c)
    return sid, cids


def _collect_fill_colors(f, cols):
    if f is None:
        return False
    if f[0] == "solid":
        cols.add(f[1][:3])
    elif f[0] in ("linear", "radial"):
        for _o, col in f[3]:
            cols.add(col[:3])
    elif f[0] == "bitmap":
        return True
    return False


def sprite_colors(info, name):
    """Couleurs RGB utilisées par le sprite : fills ET strokes
    (line styles), runs inclus."""
    sid, cids = sprite_shape_ids(info, name)
    if sid is None:
        return None
    cols = set()
    for cid in cids:
        sh = info["shapes"][cid]
        _c, _b, fills, lines, runs = E.decode_shape(
            info["body"], sh["tag"]["pos"], sh["tag"]["type"])
        stack = list(fills) + list(lines)
        for f0, f1, ln, _ct in runs:
            for f in (f0, f1, ln):
                if f is not None:
                    stack.append(f)
        for f in stack:
            if _collect_fill_colors(f, cols):
                return "BITMAP"
    return cols


def rank_mapping(current, target):
    cur = sorted(current, key=luminance)
    tgt = sorted(target, key=luminance)
    if not cur or not tgt:
        return {}
    out = {}
    for i, c in enumerate(cur):
        j = round(i * (len(tgt) - 1) / max(len(cur) - 1, 1))
        out[c] = tgt[j]
    return out


def patch_shape(content, shape_num, mapping):
    spans = RS.fill_color_spans(content, shape_num)
    buf = bytearray(content)
    n = 0
    for off, nb in spans:
        rgb = tuple(content[off:off + 3])
        if rgb in mapping:
            buf[off:off + 3] = bytes(mapping[rgb])
            n += 1
    return bytes(buf), n


def main(argv):
    if len(argv) < 4:
        print("usage: adapt_palette_sprites.py IN OUT --sprites a,b,c "
              "(--from MODDED.swf | --ramp #000000,#161a1c,#ffffff)")
        return 2
    in_p, out_p = argv[1], argv[2]
    args = argv[3:]
    sprites = []
    src_path = None
    ramp = None
    i = 0
    while i < len(args):
        if args[i] == "--sprites":
            sprites = args[i + 1].split(",")
            i += 2
        elif args[i] == "--from":
            src_path = args[i + 1]
            i += 2
        elif args[i] == "--ramp":
            ramp = []
            for hx in args[i + 1].split(","):
                hx = hx.lstrip("#")
                ramp.append(tuple(int(hx[k:k + 2], 16) for k in (0, 2, 4)))
            i += 2
        else:
            i += 1
    assert src_path or ramp, "il faut --from ou --ramp"

    info = R.parse_swf(in_p)
    src = R.parse_swf(src_path) if src_path else None

    per_cid_mapping = {}
    owner = {}
    report = []
    for name in sprites:
        sid, cids = sprite_shape_ids(info, name)
        if sid is None:
            report.append(f"{name} : ABSENT, ignoré")
            continue
        cur = sprite_colors(info, name)
        if cur == "BITMAP" or not cur:
            report.append(f"{name} : fills bitmap/vide, ignoré")
            continue
        if src is not None:
            tgt = sprite_colors(src, name)
            if tgt is None or tgt == "BITMAP" or not tgt:
                report.append(f"{name} : pas de palette source exploitable, ignoré")
                continue
        else:
            tgt = set(ramp)
        mapping = rank_mapping(cur, tgt)
        for cid in cids:
            if cid in per_cid_mapping and per_cid_mapping[cid] != mapping:
                report.append(f"{name} : shape {cid} déjà mappée par {owner[cid]}, conflit ignoré")
                continue
            per_cid_mapping.setdefault(cid, mapping)
            owner.setdefault(cid, name)
        report.append(f"{name} : {len(cids)} shapes, mapping {len(mapping)} couleurs")

    new_contents = {}
    total = 0
    for cid, mapping in per_cid_mapping.items():
        sh = info["shapes"][cid]
        content = info["body"][sh["tag"]["pos"]:sh["tag"]["pos"] + sh["tag"]["len"]]
        patched, n = patch_shape(content, sh["shape_num"], mapping)
        if patched != content:
            new_contents[cid] = patched
            total += n

    out = bytearray(info["body"][:info["header_len"]])
    pos2cid = {sh["tag"]["pos"]: cid for cid, sh in info["shapes"].items()}
    for tag in info["tags"]:
        cid = pos2cid.get(tag["pos"])
        if cid is not None and cid in new_contents:
            out += T.encode_tag(tag["type"], new_contents[cid])
        else:
            out += tag["raw"]

    tmp = out_p + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out)))
        fh.write(zlib.compress(bytes(out), 9))

    check = R.parse_swf(tmp)
    assert len(check["tags"]) == len(info["tags"]), "nombre de tags différent"
    bhash = T.bitmap_hashes(info)
    chash = T.bitmap_hashes(check)
    allowed = set()
    for m in per_cid_mapping.values():
        allowed |= set(m.values())
    bad = 0
    for cid in info["shapes"]:
        b = T.shape_geom_fill(info["body"], info["shapes"][cid], bhash)
        c = T.shape_geom_fill(check["body"], check["shapes"][cid], chash)
        if cid in new_contents:
            if b is None or c is None or b[0] != c[0]:
                bad += 1
                print(f"  shape {cid} : géométrie altérée !")
        else:
            bc = info["body"][info["shapes"][cid]["tag"]["pos"]:
                              info["shapes"][cid]["tag"]["pos"] + info["shapes"][cid]["tag"]["len"]]
            cc = check["body"][check["shapes"][cid]["tag"]["pos"]:
                               check["shapes"][cid]["tag"]["pos"] + check["shapes"][cid]["tag"]["len"]]
            if bc != cc:
                bad += 1
                print(f"  shape {cid} : modifiée hors périmètre !")
    assert bad == 0, f"{bad} problèmes de vérification"
    os.replace(tmp, out_p)
    for line in report:
        print(" ", line)
    print(f"Écrit : {out_p} ({os.path.getsize(out_p)} octets), "
          f"{len(new_contents)} shapes patchées ({total} couleurs)")
    print("Vérification OK : géométrie intacte, périmètre respecté.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
