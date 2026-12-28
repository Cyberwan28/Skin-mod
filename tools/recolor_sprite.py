#!/usr/bin/env python3
"""Recolorise un sprite du fichier de base en gardant son animation
actuelle (géométrie, frames, profondeurs inchangées) : seuls les
octets de couleur des fills des shapes du sprite sont réécrits.

Cas d'usage : sprites « outdated » des mods anciens (animations
restructurées entre versions du jeu, correspondance frame par
frame impossible). On applique alors l'esprit du moddé aux shapes
actuelles :
- mode `flatten`  : tous les fills solides (et stops de dégradés)
  deviennent une couleur unie (#e0e0e0 par défaut) avec la courbe
  d'alpha du sprite moddé (alpha par frame, interpolée) ;
- mode `palette`  : transfert de palette par luminance — les
  couleurs actuelles du sprite sont triées par luminance et
  remplacées par celles du sprite moddé de même rang (les
  alphas actuels sont conservés).

Vérification intégrée : seule la géométrie des shapes cibles doit
rester identique (hash géométrique inchangé), les autres shapes
sont octet pour octet identiques, nombre de tags inchangé.

Usage :
  python3 tools/recolor_sprite.py <base.swf> <modde.swf> <sortie.swf>
                                  <nom_sprite> <flatten|palette>
                                  [--color RRGGBB]
"""

import collections
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import transplant_shapes as T

TW = 20


def shape_num_of(tag_type):
    return {2: 1, 22: 2, 32: 3, 83: 4}[tag_type]


def fill_color_spans(content, shape_num):
    """[(offset, nb_octets_couleur)] de TOUTES les couleurs (solides
    + stops de dégradés) du contenu brut d'une shape : array
    d'en-tête ET arrays NewStyles du flux d'arêtes (les fills
    effectifs y vivent souvent)."""
    use_alpha = shape_num >= 3
    nb = 4 if use_alpha else 3
    br = R.BitReader(content, 0)
    br.u16()
    R.read_rect(br)
    if shape_num == 4:
        R.read_rect(br)
        br.read(8)
    spans = []

    def read_color():
        br.align()
        spans.append((br.pos, nb))
        br.bytes(nb)

    def read_one_fill():
        t = br.u8()
        if t == 0x00:
            read_color()
        elif t in (0x10, 0x12, 0x13):
            R._read_matrix_dec(br)
            br.read(2)
            br.read(2)
            ns = br.read(4)
            for _ in range(ns):
                br.u8()
                read_color()
            if t == 0x13:
                br.sread(16)
        elif t in (0x40, 0x41, 0x42, 0x43):
            br.u16()
            R._read_matrix_dec(br)
        else:
            raise ValueError(f"fill type {t:#x} non géré")

    def read_fills():
        n = br.u8()
        if shape_num > 1 and n == 0xFF:
            n = br.u16()
        for _ in range(n):
            read_one_fill()

    def read_lines():
        n = br.u8()
        if n == 0xFF:
            n = br.u16()
        for _ in range(n):
            br.u16()
            if shape_num == 4:
                br.read(2)
                join = br.read(2)
                has_fill = br.read(1)
                br.read(1)
                br.read(1)
                br.read(1)
                br.read(5)
                br.read(1)
                br.read(2)
                if join == 2:
                    br.u16()
                if has_fill:
                    read_one_fill()
                else:
                    read_color()
            else:
                read_color()

    read_fills()
    read_lines()
    nfb = br.read(4)
    nlb = br.read(4)
    while True:
        if br.read(1):
            straight = br.read(1)
            nb2 = br.read(4) + 2
            if straight:
                if br.read(1):
                    br.sread(nb2)
                    br.sread(nb2)
                else:
                    br.read(1)
                    br.sread(nb2)
            else:
                for _ in range(4):
                    br.sread(nb2)
        else:
            ns = br.read(1)
            ls = br.read(1)
            f1 = br.read(1)
            f0 = br.read(1)
            mv = br.read(1)
            if not any((ns, ls, f1, f0, mv)):
                break
            if mv:
                mb = br.read(5)
                br.sread(mb)
                br.sread(mb)
            if f0:
                br.read(nfb)
            if f1:
                br.read(nfb)
            if ls:
                br.read(nlb)
            if ns:
                read_fills()
                read_lines()
                nfb = br.read(4)
                nlb = br.read(4)
    return spans


def shape_content(info, cid):
    sh = info["shapes"][cid]
    return info["body"][sh["tag"]["pos"]:sh["tag"]["pos"] + sh["tag"]["len"]]


def sprite_shape_ids(info, sprite_name):
    names = E.sprite_names(info["body"], info["tags"])
    inv = {v: k for k, v in names.items()}
    sid = inv[sprite_name]
    placements = T.all_placements(info["body"], info["tags"])[sid]
    first_frame = {}
    for fi, fr in enumerate(placements):
        for cid, _m in fr.values():
            if cid in info["shapes"] and cid not in first_frame:
                first_frame[cid] = fi
    return placements, first_frame


def solid_colors_of_sprite(info, sprite_name):
    """Couleurs (RGB) du sprite : array d'en-tête ET fills des
    runs NewStyles (les fills effectifs y vivent souvent)."""
    placements, first_frame = sprite_shape_ids(info, sprite_name)
    colors = set()
    for cid in first_frame:
        sh = info["shapes"][cid]
        _c, _b, fills, _l, runs = E.decode_shape(
            info["body"], sh["tag"]["pos"], sh["tag"]["type"])
        stack = list(fills)
        for f0, f1, _ln, _ct in runs:
            for f in (f0, f1):
                if f is not None:
                    stack.append(f)
        while stack:
            f = stack.pop()
            if f[0] == "solid":
                colors.add(f[1][:3])
            elif f[0] in ("linear", "radial"):
                for _off, col in f[3]:
                    colors.add(col[:3])
    return colors


def luminance(rgb):
    return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]


def palette_mapping(current_colors, modded_colors):
    cur = sorted(current_colors, key=luminance)
    mod = sorted(modded_colors, key=luminance)
    if not cur or not mod:
        return {}
    out = {}
    for i, c in enumerate(cur):
        j = round(i * (len(mod) - 1) / max(len(cur) - 1, 1))
        out[c] = mod[j]
    return out


def modded_alpha_curve(mod, sprite_name):
    """[(fraction_frame, alpha)] depuis les fills solides du sprite
    moddé (premier fill solide par frame)."""
    placements, first_frame = sprite_shape_ids(mod, sprite_name)
    n = len(placements)
    pts = []
    seen = {}
    for fi, fr in enumerate(placements):
        for cid, _m in fr.values():
            if cid in mod["shapes"] and cid in first_frame and first_frame[cid] == fi \
                    and cid not in seen:
                seen[cid] = fi
                sh = mod["shapes"][cid]
                try:
                    _c, _b, fills, _l, _r = E.decode_shape(
                        mod["body"], sh["tag"]["pos"], sh["tag"]["type"])
                except Exception:
                    continue
                for f in fills:
                    if f[0] == "solid":
                        pts.append((fi / max(n - 1, 1), f[1][3]))
                        break
    pts.sort()
    return pts


def alpha_at(curve, t):
    if not curve:
        return 255
    if t <= curve[0][0]:
        return curve[0][1]
    if t >= curve[-1][0]:
        return curve[-1][1]
    for i in range(len(curve) - 1):
        (t0, a0), (t1, a1) = curve[i], curve[i + 1]
        if t0 <= t <= t1:
            if t1 == t0:
                return a1
            return round(a0 + (a1 - a0) * (t - t0) / (t1 - t0))
    return curve[-1][1]


def main(argv):
    if len(argv) < 6:
        print("usage : recolor_sprite.py <base.swf> <modde.swf> "
              "<sortie.swf> <sprite> <flatten|palette> [--color RRGGBB]",
              file=sys.stderr)
        return 2
    base_path, mod_path, out_path = argv[1:4]
    sprite = argv[4]
    mode = argv[5]
    flat_rgb = (224, 224, 224)
    for i, a in enumerate(argv):
        if a == "--color" and i + 1 < len(argv):
            flat_rgb = tuple(int(argv[i + 1][j:j + 2], 16) for j in (0, 2, 4))

    base = R.parse_swf(base_path)
    mod = R.parse_swf(mod_path)

    placements, first_frame = sprite_shape_ids(base, sprite)
    n_frames = len(placements)
    print(f"sprite {sprite} : {n_frames} frames, "
          f"{len(first_frame)} shapes uniques")

    mapping = None
    curve = None
    if mode == "palette":
        cur_colors = solid_colors_of_sprite(base, sprite)
        mod_colors = solid_colors_of_sprite(mod, sprite)
        mapping = palette_mapping(cur_colors, mod_colors)
        print(f"palette : {len(cur_colors)} couleurs actuelles -> "
              f"{len(mod_colors)} couleurs moddées")
        for c in sorted(mapping, key=luminance):
            print(f"   #%02x%02x%02x -> #%02x%02x%02x" % (c + mapping[c]))
    elif mode == "flatten":
        curve = modded_alpha_curve(mod, sprite)
        print(f"courbe alpha moddée : {curve}")
    else:
        print(f"mode inconnu : {mode}", file=sys.stderr)
        return 2

    new_contents = {}
    for cid in first_frame:
        sh = base["shapes"][cid]
        content = bytearray(shape_content(base, cid))
        spans = fill_color_spans(bytes(content), sh["shape_num"])
        if not spans:
            continue
        if mode == "flatten":
            t = first_frame[cid] / max(n_frames - 1, 1)
            alpha = alpha_at(curve, t)
            rgb = flat_rgb
        for off, nb in spans:
            cur_rgb = tuple(content[off:off + 3])
            if mode == "flatten":
                new_rgb = rgb
                new_a = alpha
            else:
                new_rgb = mapping.get(cur_rgb, cur_rgb)
                new_a = content[off + 3] if nb == 4 else 255
            content[off:off + 3] = bytes(new_rgb)
            if nb == 4:
                content[off + 3] = new_a
        new_contents[cid] = bytes(content)

    out = bytearray(base["body"][:base["header_len"]])
    for tag in base["tags"]:
        replaced = False
        if tag["type"] in (2, 22, 32, 83):
            br = R.BitReader(base["body"], tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                out += R.encode_tag(tag["type"], new_contents[cid]) \
                    if hasattr(R, "encode_tag") else T.encode_tag(tag["type"], new_contents[cid])
                replaced = True
        if not replaced:
            out += tag["raw"]

    header = b"CWS" + bytes([base["ver"]]) + struct.pack("<I", 8 + len(out))
    tmp_path = out_path + ".tmp"
    with open(tmp_path, "wb") as fh:
        fh.write(header)
        fh.write(zlib.compress(bytes(out), 9))

    # Vérification : géométrie inchangée, autres shapes identiques
    check = R.parse_swf(tmp_path)
    assert len(check["tags"]) == len(base["tags"]), "nombre de tags différent"
    bhash = T.bitmap_hashes(base)
    chash = T.bitmap_hashes(check)
    def run_colors(info, cid):
        sh = info["shapes"][cid]
        _c, _b, _f, _l, runs = E.decode_shape(
            info["body"], sh["tag"]["pos"], sh["tag"]["type"])
        cols = set()
        for f0, f1, _ln, _ct in runs:
            for f in (f0, f1):
                if f is None:
                    continue
                if f[0] == "solid":
                    cols.add(f[1][:3])
                elif f[0] in ("linear", "radial"):
                    for _o, col in f[3]:
                        cols.add(col[:3])
        return cols

    allowed = {flat_rgb} if mode == "flatten" else set(mapping.values())
    bad = 0
    for cid in base["shapes"]:
        b = T.shape_geom_fill(base["body"], base["shapes"][cid], bhash)
        c = T.shape_geom_fill(check["body"], check["shapes"][cid], chash)
        if cid in new_contents:
            if b is None or c is None or b[0] != c[0]:
                bad += 1
                print(f"  shape {cid} : géométrie altérée !")
            extra = run_colors(check, cid) - allowed
            if extra:
                bad += 1
                print(f"  shape {cid} : couleurs non patchées restantes {extra}")
        else:
            if shape_content(base, cid) != shape_content(check, cid):
                bad += 1
                print(f"  shape {cid} : modifiée hors périmètre !")
    assert bad == 0, f"{bad} problèmes de vérification"
    os.replace(tmp_path, out_path)
    print(f"Écrit : {out_path} ({os.path.getsize(out_path)} octets), "
          f"{len(new_contents)} shapes recolorées.")
    print("Vérification OK : géométrie intacte, périmètre respecté.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
