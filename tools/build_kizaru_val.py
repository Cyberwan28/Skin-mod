#!/usr/bin/env python3
"""Génère `KizaruVal/` : les pièces Kizaru (source = Gfx Commando Val
du mod « GOES OVER COMMANDO VAL ») transposées dans les cadres du
skin TechnoNinja, par la transformation EXACTE issue des matrices des
sprites `a_<Partie>_Commando` / `a_<Partie>_TechNinja` des deux
fichiers Gfx complets (même méthode que le mod Trunks v1.1.6+) :
`p_cible = T(p_source)` dans l'espace shape, T = M_Techno^-1 ∘ M_Commando.

Contrairement à Trunks, les pièces Kizaru sont des silhouettes
remplies d'une texture bitmap : le SVG généré contient la silhouette
transposée (remplissage magenta = placeholder, remplacé par
l'encodeur) et `bitmaps.json` donne, par pièce, le fichier de données
bitmap (corps du tag DefineBitsLossless2 source, recopié tel quel),
ses dimensions et la matrice de remplissage transposée
(M_cible = T ∘ M_source, en twips).

Les pièces TechnoNinja sans équivalent Commando (les 38 variantes
d'arme « poings »/gauntlets) ne sont pas générées : elles gardent
leur dessin d'origine dans le SWF construit.

Usage : python3 tools/build_kizaru_val.py
"""

import csv
import json
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import replace_shapes_in_swf as R
import export_swf_shapes_svg as E

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_SWF = os.path.join(ROOT, "Gfx_Kizaru_CommandoVal.swf")
TARGET_SWF = os.path.join(ROOT, "Gfx_TechnoNinja.swf")
OUT = os.path.join(ROOT, "KizaruVal")
TW = 20.0


def frame0_placements(body, tags):
    """sprite_id -> {depth: (cid, matrice)} à la première ShowFrame."""
    out = {}
    for t in tags:
        if t["type"] != 39:
            continue
        br = R.BitReader(body, t["pos"])
        sid = br.u16()
        br.u16()
        layers = {}
        end = t["pos"] + t["len"]
        while br.pos < end:
            hdr, = struct.unpack_from("<H", body, br.pos)
            br.pos += 2
            tt, tl = hdr >> 6, hdr & 0x3F
            if tl == 0x3F:
                tl, = struct.unpack_from("<I", body, br.pos)
                br.pos += 4
            tag_end = br.pos + tl
            if tt == 1:
                out[sid] = dict(layers)
                break
            if tt == 26:  # PlaceObject2 (ordre fichier : cid puis matrice)
                flags = br.u8()
                depth = br.u16()
                if flags & 0x20:
                    while br.u8():
                        pass
                if flags & 0x10:
                    br.u16()
                cid = br.u16() if flags & 0x02 else layers.get(depth, (None, None))[0]
                mat = R._read_matrix_dec(br) if flags & 0x04 else layers.get(depth, (None, None))[1]
                if cid is not None:
                    layers[depth] = (cid, mat)
            elif tt == 4:  # PlaceObject v1
                cid = br.u16()
                depth = br.u16()
                layers[depth] = (cid, R._read_matrix_dec(br))
            br.pos = tag_end
    return out


def to_aff(m):
    """Matrice SWF (sx,sy,r0,r1,tx,ty) twips -> affine (a,b,c,d,e,f)."""
    if m is None:
        return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    sx, sy, r0, r1, tx, ty = m
    return (sx, r0, r1, sy, float(tx), float(ty))


def from_aff(a, b, c, d, e, f):
    return (a, d, b, c, e, f)


def apply_px(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e / TW, b * x + d * y + f / TW)


def xform_runs(runs, T_aff, T_tuple):
    """Transporte contours et matrices de remplissage par T."""
    out = []
    bitmap_mats = []
    for f0, f1, ln, contours in runs:
        new_contours = []
        for cont in contours:
            nc = []
            for seg in cont:
                if seg[0] == "M":
                    nc.append(("M", apply_px(T_aff, seg[1][0], seg[1][1])))
                elif seg[0] == "L":
                    nc.append(("L", apply_px(T_aff, seg[1][0], seg[1][1]),
                               apply_px(T_aff, seg[2][0], seg[2][1])))
                else:
                    nc.append(("Q", apply_px(T_aff, seg[1][0], seg[1][1]),
                               apply_px(T_aff, seg[2][0], seg[2][1]),
                               apply_px(T_aff, seg[3][0], seg[3][1])))
            new_contours.append(nc)

        def xfill(fill):
            if fill is None:
                return None
            if fill[0] in ("linear", "radial"):
                kind, mat, focal, stops, spread = fill
                m2 = R.compose(T_aff, to_aff(mat))
                return (kind, from_aff(*m2), focal, stops, spread)
            if fill[0] == "bitmap":
                m2 = R.compose(T_aff, to_aff(fill[3]))
                new_mat = from_aff(*m2)
                bitmap_mats.append((fill[2], new_mat))
                return ("bitmap", fill[1], fill[2], new_mat)
            return fill

        out.append((xfill(f0), xfill(f1), ln, new_contours))
    return out, bitmap_mats


def main():
    src = R.parse_swf(SOURCE_SWF)
    tgt = R.parse_swf(TARGET_SWF)
    sbody, tbody = src["body"], tgt["body"]
    snames = E.sprite_names(sbody, src["tags"])
    tnames = E.sprite_names(tbody, tgt["tags"])
    spl = frame0_placements(sbody, src["tags"])
    tpl = frame0_placements(tbody, tgt["tags"])
    sparts = {n[:-len("_Commando")]: s for s, n in snames.items()
              if n.endswith("_Commando")}
    tparts = {n[:-len("_TechNinja")]: s for s, n in tnames.items()
              if n.endswith("_TechNinja")}
    bitmaps = E.parse_bitmaps(sbody, src["tags"])

    # Corps bruts des tags bitmap source (après le cid u16), recopiés tels quels.
    bitmap_bodies = {}
    for t in src["tags"]:
        if t["type"] in (20, 36):
            br = R.BitReader(sbody, t["pos"])
            bid = br.u16()
            bitmap_bodies[bid] = sbody[br.pos:t["pos"] + t["len"]]

    os.makedirs(os.path.join(OUT, "bitmapdata"), exist_ok=True)
    manifest = {}
    rows = []
    for part in sorted(set(sparts) & set(tparts)):
        s_layers = sorted(spl.get(sparts[part], {}).items())
        t_layers = sorted(tpl.get(tparts[part], {}).items())
        for (sd, (scid, smat)), (td, (tcid, tmat)) in zip(s_layers, t_layers):
            T_aff = R.compose(R.invert(to_aff(tmat)), to_aff(smat))
            if part == "a_WeaponSwordLand":
                # Cas spécial (vérifié par superposition des silhouettes) :
                # Commando dessine cette pièce à l'horizontale, TechnoNinja
                # à la verticale. On tourne la source de 90° autour du
                # centre de sa boîte englobante AVANT la transposition,
                # pour le garder dans la convention du skin de base.
                pts = []
                for _f0, _f1, _ln, contours in sruns:
                    for cont in contours:
                        seglist = [q for q in cont if q[0] in ("L", "Q")]
                        pts += R.sample_contour(seglist, 16)
                cx = (min(q[0] for q in pts) + max(q[0] for q in pts)) / 2
                cy = (min(q[1] for q in pts) + max(q[1] for q in pts)) / 2
                rot = (0.0, 1.0, -1.0, 0.0, TW * (cx + cy), TW * (cy - cx))
                T_aff = R.compose(T_aff, rot)
                special = "rotation 90° (convention TechnoNinja) + "
            else:
                special = ""
            T_tuple = from_aff(*T_aff)
            ssh = src["shapes"][scid]
            tsh = tgt["shapes"][tcid]
            _c, sbounds, sfills, slines, sruns = E.decode_shape(
                sbody, ssh["tag"]["pos"], ssh["tag"]["type"])
            runs, bitmap_mats = xform_runs(sruns, T_aff, T_tuple)
            svg, _notes = E.shape_to_svg(
                tcid, tsh["bounds"], [], [], runs,
                bitmaps=bitmaps, embed=False)
            with open(os.path.join(OUT, f"{tcid}.svg"), "w") as f:
                f.write(svg)
            tw = (tsh["bounds"][1] - tsh["bounds"][0]) / TW
            th = (tsh["bounds"][3] - tsh["bounds"][2]) / TW
            kind = "bitmap" if bitmap_mats else "vectoriel"
            adapt = f"placement exact (réf. Commando), {special}{kind}"
            if bitmap_mats:
                bid, mat = bitmap_mats[0]
                img = bitmaps.get(bid)
                data_name = f"bitmapdata/{bid}.bin"
                with open(os.path.join(OUT, data_name), "wb") as f:
                    f.write(bitmap_bodies[bid])
                manifest[str(tcid)] = {
                    "source_bitmap": bid,
                    "data": data_name,
                    "w": img.width, "h": img.height,
                    "matrix": [round(float(v), 6) for v in mat],
                }
                adapt += f" bitmap#{bid}"
            rows.append((f"{tcid}.svg", f"Kizaru/{scid}.svg", E.fmt(tw),
                         E.fmt(th), part, adapt))
            print(f"{tcid}.svg : {part} (source {scid}), {kind}")

    with open(os.path.join(OUT, "bitmaps.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    with open(os.path.join(OUT, "mapping.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["fichier (TechnoNinja)", "source du dessin", "width",
                     "height", "partie", "adaptation"])
        wr.writerows(rows)
    matched = {p for p in tparts if p in sparts}
    print(f"{len(rows)} fichiers générés dans KizaruVal/")
    print("Parties TechNinja non couvertes (origine conservée) :",
          len(tparts) - len(matched))


if __name__ == "__main__":
    sys.exit(main())
