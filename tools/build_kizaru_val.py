#!/usr/bin/env python3
"""Génère `KizaruVal/` : les pièces Kizaru (source = Gfx Commando Val
du mod « GOES OVER COMMANDO VAL ») transposées dans les cadres du
skin TechnoNinja, par la transformation EXACTE issue des matrices des
sprites `a_<Partie>_Commando` / `a_<Partie>_TechNinja` des deux
fichiers Gfx complets (même méthode que le mod Trunks v1.1.6+) :
`p_cible = T(p_source)` dans l'espace shape, T = M_Techno^-1 ∘ M_Commando.

Les pièces Kizaru sont des silhouettes remplies d'une texture bitmap.
Le moteur du jeu recolorise les palettes (équipe/adversaire) en
remplaçant les couleurs de remplissage vectoriel exactes du skin
d'origine — et il IGNORE les fills bitmap, qui deviennent alors
invisibles (vérifié en jeu : tout le skin disparaît hors couleur
classique, sauf les pièces vectorielles d'origine). Les textures
sont donc **vectorisées** ici : chaque texture est quantifiée
(≤ 256 couleurs, alpha conserve en 16 seaux — le moteur ignore
l'alpha des bitmaps mais respecte celui des fills vectoriels)
puis découpée en rectangles de
couleur constante (rectangulation des lignes), transformés par
T ∘ M_source comme la silhouette. Le rendu en couleur classique est
quasi identique à la texture d'origine, et la pièce reste visible
sur toutes les palettes (ses couleurs, hors correspondance exacte
avec les couleurs de base TechnoNinja, ne sont simplement pas
recolorisées). Les pièces à texture entièrement transparente (les
yeux dans le mod source) deviennent des silhouettes alpha 0.

Les pièces TechnoNinja sans équivalent Commando (les 38 variantes
d'arme « poings »/gauntlets) ne sont pas générées : elles gardent
leur dessin d'origine dans le SWF construit.

Usage : python3 tools/build_kizaru_val.py
"""

import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_SWF = os.path.join(ROOT, "Gfx_Kizaru_CommandoVal.swf")
TARGET_SWF = os.path.join(ROOT, "Gfx_TechnoNinja.swf")
OUT = os.path.join(ROOT, "KizaruVal")
TW = 20.0
MAX_COLORS = 256
ALPHA_LEVELS = 16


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


def apply_tex(m, x, y):
    """Matrice affine en twips (texel -> twips) : sortie en pixels shape."""
    a, b, c, d, e, f = m
    return ((a * x + c * y + e) / TW, (b * x + d * y + f) / TW)


def transform_contours(contours, T_aff):
    out = []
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
        out.append(nc)
    return out


def silhouette_mask(contours, Ainv, size):
    """Masque des pixels de la texture couverts par la silhouette.

    `Ainv` ramène les coordonnées shape (px) dans l'espace texture.
    Remplissage selon la parité de profondeur d'emboîtement."""
    polys = []
    for cont in contours:
        seglist = [s for s in cont if s[0] in ("L", "Q")]
        pts = [R.apply_affine(Ainv, x * TW, y * TW)
               for x, y in R.sample_contour(seglist, 16)]
        if len(pts) >= 3:
            polys.append(pts)
    mask = Image.new("L", size, 0)
    dr = ImageDraw.Draw(mask)
    for i, pts in enumerate(polys):
        depth = sum(1 for j, q in enumerate(polys)
                    if j != i and R.point_in_poly(pts[0], q))
        dr.polygon(pts, fill=255 if depth % 2 == 0 else 0)
    return mask


def rectangulate(labels):
    """Rectangles maximaux par fusion verticale de runs horizontaux.

    `labels` : lignes de clefs de remplissage (ou None). Émet
    (clef, (x0, y0, x1, y1)) en coordonnées pixel."""
    rects = []
    active = {}
    height = len(labels)
    for y, row in enumerate(labels):
        new_active = {}
        x = 0
        width = len(row)
        while x < width:
            key = row[x]
            if key is None:
                x += 1
                continue
            x0 = x
            while x < width and row[x] == key:
                x += 1
            akey = (x0, x, key)
            new_active[akey] = active.get(akey) or [x0, y, x, None]
        for akey, r in active.items():
            if akey not in new_active:
                r[3] = y
                rects.append((akey[2], tuple(r)))
        active = new_active
    for akey, r in active.items():
        r[3] = height
        rects.append((akey[2], tuple(r)))
    return rects


def vectorize_bitmap_run(fill, contours, T_aff, bitmaps):
    """Convertit un run à remplissage bitmap en runs vectoriels pleins.

    Les rectangles de couleur constante (issus de la texture
    quantifiée) sont transportés par P = T ∘ M_source."""
    _kind, _type, bid, mat = fill
    img = bitmaps[bid]
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    M = to_aff(mat)
    P = R.compose(T_aff, M)
    mask = silhouette_mask(contours, R.invert(M), img.size)
    width, height = img.size
    px = img.load()
    mp = mask.load()
    masked = Image.new("RGB", (width, height), (0, 0, 0))
    mpx = masked.load()
    uniques = set()
    for yy in range(height):
        for xx in range(width):
            if mp[xx, yy] and px[xx, yy][3] > 8:
                c = px[xx, yy][:3]
                uniques.add(c)
                mpx[xx, yy] = c
    if not uniques:
        # Texture entièrement transparente (ex. les yeux du mod
        # source) : silhouette pleine en alpha 0, invisible partout.
        return [(("solid", (0, 0, 0, 0)), None, None,
                 transform_contours(contours, T_aff))]
    q = masked.quantize(colors=min(MAX_COLORS, len(uniques)),
                        method=Image.MEDIANCUT, dither=Image.NONE)
    pal = q.getpalette()
    qp = q.load()
    labels = []
    for yy in range(height):
        row = []
        for xx in range(width):
            if mp[xx, yy] and px[xx, yy][3] > 8:
                # Alpha reel conserve (seaux de 17) : avec le bon
                # decodage ARGB, les textes mous (bande du front
                # transparente, halo de l'epee) doivent rester mous.
                # Forcer l'opacite les transformait en taches noires
                # / halo jaune solide (v1.0.3).
                ab = int(round(px[xx, yy][3] / 255 * 15))
                r, g, b = pal[qp[xx, yy] * 3:qp[xx, yy] * 3 + 3]
                row.append((r, g, b, ab * 17))
            else:
                row.append(None)
        labels.append(row)
    groups = {}
    for rgba, (x0, y0, x1, y1) in rectangulate(labels):
        corners = [apply_tex(P, x0, y0), apply_tex(P, x1, y0),
                   apply_tex(P, x1, y1), apply_tex(P, x0, y1)]
        segs = [("M", corners[0])]
        segs += [("L", corners[i], corners[(i + 1) % 4]) for i in range(4)]
        groups.setdefault(rgba, []).append(segs)
    return [(("solid", rgba), None, None, cs) for rgba, cs in groups.items()]


def xform_fill(fill, T_aff):
    if fill is None or fill[0] == "solid":
        return fill
    if fill[0] in ("linear", "radial"):
        kind, mat, focal, stops, spread = fill
        return (kind, from_aff(*R.compose(T_aff, to_aff(mat))), focal, stops, spread)
    raise ValueError(f"remplissage non géré hors vectorisation : {fill[0]}")


def convert_runs(sruns, T_aff, bitmaps):
    out = []
    vectorized = False
    for f0, f1, ln, contours in sruns:
        fill = f0 if f0 is not None else f1
        if fill is not None and fill[0] == "bitmap":
            out.extend(vectorize_bitmap_run(fill, contours, T_aff, bitmaps))
            vectorized = True
        else:
            out.append((xform_fill(f0, T_aff), xform_fill(f1, T_aff), ln,
                        transform_contours(contours, T_aff)))
    return out, vectorized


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

    os.makedirs(OUT, exist_ok=True)
    rows = []
    for part in sorted(set(sparts) & set(tparts)):
        s_layers = sorted(spl.get(sparts[part], {}).items())
        t_layers = sorted(tpl.get(tparts[part], {}).items())
        for (sd, (scid, smat)), (td, (tcid, tmat)) in zip(s_layers, t_layers):
            ssh = src["shapes"][scid]
            tsh = tgt["shapes"][tcid]
            _c, sbounds, sfills, slines, sruns = E.decode_shape(
                sbody, ssh["tag"]["pos"], ssh["tag"]["type"])
            T_aff = R.compose(R.invert(to_aff(tmat)), to_aff(smat))
            special = ""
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
            runs, vectorized = convert_runs(sruns, T_aff, bitmaps)
            svg, _notes = E.shape_to_svg(tcid, tsh["bounds"], [], [], runs)
            with open(os.path.join(OUT, f"{tcid}.svg"), "w") as f:
                f.write(svg)
            tw = (tsh["bounds"][1] - tsh["bounds"][0]) / TW
            th = (tsh["bounds"][3] - tsh["bounds"][2]) / TW
            kind = "texture vectorisée" if vectorized else "vectoriel"
            adapt = f"placement exact (réf. Commando), {special}{kind}"
            rows.append((f"{tcid}.svg", f"Kizaru/{scid}.svg", E.fmt(tw),
                         E.fmt(th), part, adapt))
            print(f"{tcid}.svg : {part} (source {scid}), {kind}")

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
