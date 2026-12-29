#!/usr/bin/env python3
"""
TojiVal v3 — TRANSPLANT de l'art du mod « Jujutsu Kaisen.bmod » (fournido
par l'utilisateur) dans les 80 shapes du skin TechnoNinja de Val.

Contexte : la v1 (simple recolorisation) et la v2 (redessin à main levée)
ont été rejetées par l'utilisateur (« sincèrement horrible »). Le fichier
`Jujutsu Kaisen.bmod` contient un vrai skin Toji Fushiguro (set « Hanbok »,
personnage RageFighter) dessiné par un artiste Brawlhalla. La correspondance
des sprites est 1:1 avec TechnoNinja (mêmes noms a_Jaw_, a_Hair_,
a_Eyes*_ , a_Torso1_, a_Shin_, a_Foot1_ …), ce qui permet une
transplantation pièce par pièce, avec les bouches du set PrimalHeart
(même auteur graphique) et le katana a_WeaponGreat_Hanbok (lame courbe +
pompom blanc, comme la référence `toji inspi mod 2.png`).

Les pièces source sont copiées dans TojiSrc/ (extraites du .bmod par
tools/export_swf_shapes_svg.py). Les dégradés éventuels sont aplatis en
couleur échantillonnée au centroïde de chaque contour.

Points d'attention :
  - les pièces yeux Hanbok contiennent le visage 3/4 COMPLET (yeux,
    sourcils, nez, bouche, cicatrice) : on ne garde que les sous-contours
    des yeux/sourcils (centroïde y < 0.52·H) pour les pièces yeux Val ;
    nez exclu (cy/H ≈ 0.62) ;
  - les bouches Val par défaut/KO/Hit sont EXTRAITES des pièces yeux
    Hanbok correspondantes (290/280/282) : dents + cicatrice au coin de
    la bouche comprises ; la petite ombre de menton est exclue ;
  - Torso2/Torso2Back Hanbok portent un bas blanc + ruban bleu : recolorés
    en noir (ceinture à nœud de Toji, cf. `toji inspi mod 2.png`) ;
  - les grays des vêtements (#cdcdcf/#a2a1af/#aeaeae) deviennent un blanc
    cassé « pantalon » ;
  - le ver maudit est dessiné DANS a_Torso1_Hanbok (254) : il suit le
    transplant du torso ;
  - les WeaponFists (gants Val) n'ont pas d'équivalent Hanbok : remplissage
    peau + sangle sombre au poignet (mains nues de Toji), sur la silhouette
    de pose Val ;
  - épée : a_WeaponGreat_Hanbok (212) mis à l'échelle verticale dans les
    canevas 1/49/96.

Build :
    python3 tools/build_toji_v3.py
    python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal \
        Gfx_TechnoNinja_Toji.swf
"""
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_toji_val as B

NS = B.NS
SRC_DIR = 'TojiSrc'
DST = 'TojiVal'

SKIN_FILLS = {'#ce8866', '#a46251', '#ffcc99', '#ff926c', '#eab086',
              '#d98d5f', '#8a5a44', '#8a4f3d'}

PANTS_MAP = {'#cdcdcf': '#efeeea', '#a2a1af': '#d5d2c9', '#aeaeae': '#efeeea'}
DARK_MAP = {'#a2a1af': '#1d1f26', '#3d445a': '#111318', '#cdcdcf': '#23252c'}


# ----------------------------------------------------------------------
# Chargement des sources JJK (dégradés aplatis au centroïde)
# ----------------------------------------------------------------------
def _hex_rgb(c):
    c = c.lstrip('#')
    try:
        return tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))
    except Exception:
        return (136, 136, 136)


def _gradients(root):
    grads = {}
    for el in root.iter():
        if el.tag.endswith('}linearGradient'):
            stops = []
            for st in el:
                rgb = _hex_rgb(st.attrib.get('stop-color', '#888888'))
                try:
                    off = float(st.attrib.get('offset', '0'))
                except Exception:
                    off = 0.0
                stops.append((off, rgb))
            if not stops:
                stops = [(0.0, (136, 136, 136)), (1.0, (136, 136, 136))]
            stops.sort()
            vec = (float(el.attrib.get('x1', '0')), float(el.attrib.get('y1', '0')),
                   float(el.attrib.get('x2', '1')), float(el.attrib.get('y2', '0')))
            grads[el.attrib.get('id')] = (vec, stops)
    return grads


def _grad_color(grads, gid, sub):
    if gid not in grads:
        return '#ff00ff'
    (gx1, gy1, gx2, gy2), stops = grads[gid]
    bb = B.bbox_of(sub)
    cx = (bb[0] + bb[1]) / 2
    cy = (bb[2] + bb[3]) / 2
    ux = (cx - bb[0]) / (bb[1] - bb[0]) if bb[1] > bb[0] else 0.0
    uy = (cy - bb[2]) / (bb[3] - bb[2]) if bb[3] > bb[2] else 0.0
    t = (ux - gx1) * (gx2 - gx1) + (uy - gy1) * (gy2 - gy1)
    den = (gx2 - gx1) ** 2 + (gy2 - gy1) ** 2
    t = t / den if den > 0 else 0.5
    t = max(0.0, min(1.0, t))
    for i in range(len(stops) - 1):
        o1, c1 = stops[i]
        o2, c2 = stops[i + 1]
        if o1 <= t <= o2:
            f = (t - o1) / (o2 - o1) if o2 > o1 else 0.0
            return '#%02x%02x%02x' % tuple(
                int(c1[k] + (c2[k] - c1[k]) * f) for k in range(3))
    return '#%02x%02x%02x' % stops[-1][1]


def load_src(cid):
    """(W, H, [(fill_hex, [subpaths canvas]), ...]) — ordre du document."""
    tree = ET.parse(os.path.join(SRC_DIR, f'{cid}.svg'))
    root = tree.getroot()
    W = float(re.search(r"[-0-9.]+", root.attrib.get('width', '0')).group(0))
    H = float(re.search(r"[-0-9.]+", root.attrib.get('height', '0')).group(0))
    parent = {c: p for p in root.iter() for c in p}
    grads = _gradients(root)
    paths = []
    for el in root.iter('{' + NS + '}path'):
        fill = el.attrib.get('fill', '#000000').strip()
        subs = B.path_canvas_subpaths(el, parent)
        if fill.startswith('url('):
            gid = fill[4:fill.index(')')].lstrip('#')
            new_subs = []
            for s in subs:
                paths.append((_grad_color(grads, gid, s), [s]))
            continue
        paths.append((fill.lower(), subs))
    return W, H, paths


# ----------------------------------------------------------------------
# Bboxes cibles (depuis les SVG TechnoNinja de base, via B.load_base)
# ----------------------------------------------------------------------
def painted_bbox(paths, filt=None):
    pts = []
    for fill, subs in paths:
        if filt is not None and not filt(fill):
            continue
        for s in subs:
            if len(s) >= 3:
                pts.extend(s)
    return B.bbox_of(pts) if pts else None


def target_bbox(cid, mode='all'):
    _W, _H, paths = B.load_base(cid)
    if mode == 'nonskin':
        return painted_bbox(paths, lambda f: f not in SKIN_FILLS)
    return painted_bbox(paths)


# ----------------------------------------------------------------------
# Filtres source (basés sur le centroïde des sous-contours)
# ----------------------------------------------------------------------
def _cy_frac(sub, H):
    bb = B.bbox_of(sub)
    return (bb[2] + bb[3]) / 2 / H, bb


def eyes_filter(H):
    def keep(fill, sub):
        cyf, bb = _cy_frac(sub, H)
        # le grand contour noir multi-parties contient aussi le contour
        # du nez (long, descendant bas) : on exige aussi que le bas du
        # sous-contour reste dans la zone des yeux
        return cyf < 0.52 and bb[3] < 0.55 * H
    return keep


def mouth_filter(H):
    def keep(fill, sub):
        cyf, bb = _cy_frac(sub, H)
        if cyf < 0.70:
            return False
        # petite ombre de menton (fine, tout en bas) : exclue ; la
        # cicatrice (haute et fine, fill #a27974) est conservée
        if fill == '#a27974' and (bb[3] - bb[2]) < 3.0 and cyf > 0.90:
            return False
        return True
    return keep


# ----------------------------------------------------------------------
# Transplantation
# ----------------------------------------------------------------------
def _xform_point(p, sx, sy, tx, ty):
    return (p[0] * sx + tx, p[1] * sy + ty)


def transplant(root, src_cid, dst_bbox, mode='fill', v_anchor='top',
               src_filter=None, recolor=None, h_anchor='left', squash_y=1.0):
    _W, H, paths = load_src(src_cid)
    items = []  # (fill, sub) dans l'ordre du document
    for fill, subs in paths:
        for s in subs:
            if len(s) < 3:
                continue
            if src_filter is not None and not src_filter(fill, s):
                continue
            f = fill
            if recolor and f in recolor:
                f = recolor[f]
            items.append((f, s))
    if not items:
        raise RuntimeError(f'transplant {src_cid}: aucun sous-contour gardé')
    pts = [p for _f, s in items for p in s]
    sbb = B.bbox_of(pts)
    sw = max(1e-6, sbb[1] - sbb[0])
    sh = max(1e-6, sbb[3] - sbb[2])
    tw = dst_bbox[1] - dst_bbox[0]
    th = dst_bbox[3] - dst_bbox[2]
    if mode == 'fill':
        sx, sy = tw / sw, th / sh
        tx, ty = dst_bbox[0] - sbb[0] * sx, dst_bbox[2] - sbb[2] * sy
    elif mode == 'uniform-w':
        sx = tw / sw
        sy = sx * squash_y
        tx = dst_bbox[0] - sbb[0] * sx
        if v_anchor == 'top':
            ty = dst_bbox[2] - sbb[2] * sy
        elif v_anchor == 'bottom':
            ty = dst_bbox[3] - sbb[3] * sy
        else:  # center
            ty = (dst_bbox[2] + dst_bbox[3]) / 2 - (sbb[2] + sbb[3]) / 2 * sy
    elif mode == 'uniform-h':
        sx = sy = th / sh
        ty = dst_bbox[3] - sbb[3] * sy
        if h_anchor == 'left':
            tx = dst_bbox[0] - sbb[0] * sx
        elif h_anchor == 'right':
            tx = dst_bbox[1] - sbb[1] * sx
        else:  # center
            tx = (dst_bbox[0] + dst_bbox[1]) / 2 - (sbb[0] + sbb[1]) / 2 * sx
    elif mode == 'fit':
        # tient dans la bbox sur les deux axes, ancré bas-centre
        # (la poignée reste à sa place pour la main)
        sx = sy = min(tw / sw, th / sh)
        ty = dst_bbox[3] - sbb[3] * sy
        tx = (dst_bbox[0] + dst_bbox[1]) / 2 - (sbb[0] + sbb[1]) / 2 * sx
    else:
        raise ValueError(mode)
    # contours noirs d'abord (passes de contour sous les aplats)
    items.sort(key=lambda it: 0 if it[0] == '#000000' else 1)
    drawn = []
    for fill, s in items:
        ns = [_xform_point(p, sx, sy, tx, ty) for p in s]
        B.add_poly(root, ns, fill)
        drawn.append((fill, ns))
    return drawn


def brassard(root, drawn, frac_a=0.52, frac_b=0.70, fill='#23242b'):
    """Sangle sombre autour de l'avant-bras transplanté."""
    subs = [s for _f, s in drawn if len(s) >= 3]
    bb = B.bbox_of([p for s in subs for p in s])
    x0, x1, y0, y1 = bb
    axis = 0 if (x1 - x0) >= (y1 - y0) else 1
    lo, hi = (x0, x1) if axis == 0 else (y0, y1)
    span = hi - lo
    B.band_union(root, subs, axis, lo + span * frac_a, lo + span * frac_b, fill)


def author_glove3(root, paths, W, H):
    """Mains nues façon Hanbok (#eed0b8) + sangle de poignet sombre,
    sur la silhouette de pose Val (a_WeaponFists*)."""
    subs, bb = B.fill_union(root, paths, '#eed0b8', outline_amt=0.6)
    if not subs:
        return
    x0, x1, y0, y1 = bb
    axis = 0 if (x1 - x0) >= (y1 - y0) else 1
    lo, hi = (x0, x1) if axis == 0 else (y0, y1)
    span = hi - lo
    B.band_union(root, subs, axis, lo + span * 0.55, lo + span * 0.92, '#a27974')
    B.band_union(root, subs, axis, lo + span * 0.03, lo + span * 0.22, '#26282f')


# ----------------------------------------------------------------------
# Table de correspondance Val(cible) <- source Hanbok/PrimalHeart
# ----------------------------------------------------------------------
_SIMPLE = [
    # (val, src, mode, options)
    # la zone #a27974 de Jaw_Hanbok = les cheveux de dos dessinés dans le
    # sprite : en peau (sinon elle barre la joue en diagonale noire)
    (149, 214, 'fill', {'recolor': {'#a27974': '#eed0b8'}}),
    (980, 264, 'uniform-w', {'v_anchor': 'top', 'inset': 0.09, 'squash_y': 0.88}),
    (948, 262, 'uniform-w', {'v_anchor': 'top', 'inset': 0.03, 'squash_y': 0.62}),
    (737, 254, 'fill', {}),
    (705, 252, 'fill', {}),
    (673, 250, 'fill', {'recolor': DARK_MAP}),
    (641, 248, 'fill', {'recolor': DARK_MAP}),
    (769, 256, 'fill', {}),
    (801, 258, 'fill', {}),
    (496, 238, 'fill', {'recolor': PANTS_MAP}),
    (527, 240, 'fill', {'recolor': PANTS_MAP}),
    (305, 226, 'fill', {'recolor': PANTS_MAP}),
    (337, 228, 'fill', {'recolor': PANTS_MAP}),
    (369, 230, 'fill', {'recolor': PANTS_MAP}),
    (401, 232, 'fill', {'recolor': PANTS_MAP}),
    (433, 234, 'fill', {'recolor': PANTS_MAP}),
    (465, 236, 'fill', {'recolor': PANTS_MAP}),
    (559, 242, 'fill', {'recolor': PANTS_MAP}),
    (609, 244, 'fill', {'recolor': PANTS_MAP}),
    (2485, 216, 'fill', {'recolor': PANTS_MAP}),
    (177, 218, 'fill', {'brassard': True}),
    (209, 220, 'fill', {'brassard': True}),
    (241, 222, 'fill', {'brassard': True}),
    (273, 224, 'fill', {'brassard': True}),
]

_EYES = [(1151, 290), (1123, 288), (1039, 280), (1067, 282),
         (1095, 284), (1011, 266)]

_MOUTHS_SRC = [(851, 336), (833, 334), (903, 342), (918, 344)]
_MOUTHS_EXTRACT = [(931, 290), (867, 280), (885, 282)]  # depuis les pièces yeux

_SWORDS = [1, 49, 96]


def build_piece(cid):
    W, H, base_paths = B.load_base(cid)
    root = B.new_root(W, H)
    simple = {v: (s, m, o) for v, s, m, o in _SIMPLE}
    eyes = dict(_EYES)
    if cid in simple:
        src, mode, opts = simple[cid]
        bb = target_bbox(cid, 'all')
        if opts.get('inset'):
            f = opts['inset']
            cx, cy = (bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2
            w = (bb[1] - bb[0]) * (1 - 2 * f)
            h = (bb[3] - bb[2]) * (1 - 2 * f)
            bb = (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)
        drawn = transplant(root, src, bb, mode=mode,
                           v_anchor=opts.get('v_anchor', 'top'),
                           recolor=opts.get('recolor'),
                           squash_y=opts.get('squash_y', 1.0))
        if opts.get('brassard'):
            brassard(root, drawn)
    elif cid in eyes:
        src = eyes[cid]
        _sw, sH, _sp = load_src(src)
        transplant(root, src, target_bbox(cid, 'nonskin'), mode='uniform-w',
                   v_anchor='center', src_filter=eyes_filter(sH))
    elif cid in dict(_MOUTHS_SRC):
        transplant(root, dict(_MOUTHS_SRC)[cid], target_bbox(cid, 'all'),
                   mode='fill')
    elif cid in dict(_MOUTHS_EXTRACT):
        src = dict(_MOUTHS_EXTRACT)[cid]
        _sw, sH, _sp = load_src(src)
        # uniform-w ancré en bas : le mode 'fill' écrasait les dents et la
        # cicatrice dans la bbox très plate des bouches Val de base
        transplant(root, src, target_bbox(cid, 'all'), mode='uniform-w',
                   v_anchor='bottom', src_filter=mouth_filter(sH))
    elif cid in B.GLOVE_CIDS or cid in (2513, 2514, 2547):
        author_glove3(root, base_paths, W, H)
    elif cid in _SWORDS:
        transplant(root, 212, target_bbox(cid, 'all'), mode='fit')
    else:
        raise RuntimeError(f'cid {cid} non mappé en v3')
    tree = ET.ElementTree(root)
    out = os.path.join(DST, f'{cid}.svg')
    tree.write(out, encoding='UTF-8', xml_declaration=True)
    return W, H


def main():
    os.makedirs(DST, exist_ok=True)
    for f in os.listdir(DST):
        if f.endswith('.svg'):
            os.remove(os.path.join(DST, f))
    src_files = sorted(int(f[:-4]) for f in os.listdir(B.SRC)
                       if f.endswith('.svg') and f[:-4].isdigit())
    for cid in src_files:
        if cid == 2546:
            shutil.copyfile(os.path.join(B.SRC, f'{cid}.svg'),
                            os.path.join(DST, f'{cid}.svg'))
            txt = open(os.path.join(B.SRC, f'{cid}.svg'), encoding='utf-8').read()
            m1 = re.search(r'width="([\d.]+)px"', txt)
            m2 = re.search(r'height="([\d.]+)px"', txt)
            W = float(m1.group(1)) if m1 else 0
            H = float(m2.group(1)) if m2 else 0
        else:
            W, H = build_piece(cid)
        print(f"{cid}.svg OK")
    print(f"\n{len(src_files)} pièces écrites dans {DST}/")
    return 0


if __name__ == '__main__':
    sys.exit(main())
