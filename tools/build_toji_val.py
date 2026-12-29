#!/usr/bin/env python3
"""
TojiVal v2 — REDESSIN COMPLET des 80 shapes du skin TechnoNinja de Val
en Toji Fushiguro (d'après `inspi toji mod.jpg`).

La v1 ne faisait que recolorer les silhouettes de Val : le personnage
restait du Val. Ici, chaque pièce est réautorisée en coordonnées canvas
(mêmes width/height que la base, pour garder l'enregistrement du rig) :

  - visage reconstruit : mâchoire anguleuse (149), yeux étroits et
    paupières lourdes redessinés par variante (1011/1039/1067/1095/1123/
    1151), bouches réautorises (833/851/867/885/903/918/931) avec la
    cicatrice au coin ;
  - cheveux entièrement nouveaux (980/948) : masse en désordre, pointes,
    frange longue et inégale sur le front ; oreilles reprises de la base
    aux mêmes endroits ;
  - ver maudit violet autour du cou (dans 980) ;
  - torse t-shirt noir avec plis (641/673/705/737/769/801), avant-bras
    nus réautorises avec brassard à clous (177/209/241/273) ;
  - pantalon blanc ample : taille avec ceinture (496), jambe (527),
    tibias en tissu plissé avec ourlet (305…465), chaussures noires
    redessinées (559/609/2485) ;
  - gants : silhouette de pose conservée mais dessin refait (brassard
    sombre, 3 sangles, protège-doigts, disque bordeaux au poignet) ;
  - katana courbé à pompon blanc (1/49/96), repris de la v1.

Pour les pièces de membres/torse, la silhouette de pose est extraite du
contour noir de la base (l'animation doit rester alignée) et tout le
dessin interne est nouveau. Le visage et les cheveux sont autorisés de
zéro dans le canevas.

Build :
    python3 tools/build_toji_val.py
    python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal \
        Gfx_TechnoNinja_Toji.swf
"""
import csv
import math
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

NS = 'http://www.w3.org/2000/svg'
ET.register_namespace('', NS)
ET.register_namespace('ffdec', 'https://www.free-decompiler.com/flash')
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')
SRC = 'TechnoNinja'
DST = 'TojiVal'

# ----------------------------------------------------------------------
# Infra : transforms et lecture des contours de la base (espace canvas)
# ----------------------------------------------------------------------
def parse_transform(s):
    if not s:
        return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    m = re.match(r'matrix\(([^)]*)\)', s)
    if m:
        v = [float(x) for x in m.group(1).split(',')]
        return tuple(v[:6])
    return (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def compose(m2, m1):
    a, b, c, d, e, f = m1
    A, B, C, D, E, F = m2
    return (A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d,
            A * e + C * f + E, B * e + D * f + F)


def apply_affine(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def path_canvas_subpaths(el, parent):
    chain = []
    node = el
    while node in parent:
        node = parent[node]
        if node.tag.endswith('}g') and 'transform' in node.attrib:
            chain.append(parse_transform(node.attrib['transform']))
    total = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    for mt in chain:
        total = compose(mt, total)
    d = el.attrib.get('d', '')
    toks = re.findall(r'[MLQZ]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', d)
    subs, cur_sub = [], []
    cur = (0.0, 0.0)
    i = 0
    cmd = None
    def num():
        nonlocal i
        v = float(toks[i]); i += 1
        return v
    while i < len(toks):
        t = toks[i]
        if t in 'MLQZ':
            cmd = t; i += 1
        if cmd == 'Z':
            if cur_sub:
                subs.append(cur_sub); cur_sub = []
            continue
        if cmd == 'M':
            x, y = num(), num()
            if cur_sub:
                subs.append(cur_sub)
            cur_sub = [(x, y)]; cur = (x, y); cmd = 'L'
            continue
        if cmd == 'L':
            x, y = num(), num()
            cur_sub.append((x, y)); cur = (x, y)
            continue
        if cmd == 'Q':
            cx, cy = num(), num()
            x, y = num(), num()
            x0, y0 = cur
            for kk in range(1, 9):
                tt = kk / 8
                cur_sub.append(((1 - tt) ** 2 * x0 + 2 * (1 - tt) * tt * cx + tt * tt * x,
                                (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * cy + tt * tt * y))
            cur = (x, y)
            continue
        i += 1
    if cur_sub:
        subs.append(cur_sub)
    return [[apply_affine(total, x, y) for x, y in sub] for sub in subs if len(sub) >= 2]


def load_base(cid):
    tree = ET.parse(os.path.join(SRC, f'{cid}.svg'))
    root = tree.getroot()
    W = float(re.search(r"[-0-9.]+", root.attrib.get('width', '0')).group(0))
    H = float(re.search(r"[-0-9.]+", root.attrib.get('height', '0')).group(0))
    parent = {c: p for p in root.iter() for c in p}
    paths = []
    for el in root.iter(f'{{{NS}}}path'):
        fill = el.attrib.get('fill', '').strip().lower()
        paths.append((fill, path_canvas_subpaths(el, parent)))
    return W, H, paths


def bbox_of(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs), max(xs), min(ys), max(ys))


def black_subpaths(paths):
    out = []
    for fill, subs in paths:
        if fill == '#000000':
            out.extend(subs)
    return [s for s in out if len(s) >= 3]


def silhouette(paths):
    """Plus gros sous-contour noir + suivants s'il ne couvre pas la masse."""
    subs = black_subpaths(paths)
    if not subs:
        return []
    subs.sort(key=lambda s: -len(s))
    main = subs[0]
    return main


def fill_bbox(paths, fills):
    pts = []
    for fill, subs in paths:
        if fill in fills:
            for s in subs:
                pts.extend(s)
    return bbox_of(pts) if pts else None


# ----------------------------------------------------------------------
# Auteurs de polygones
# ----------------------------------------------------------------------
def fmt(v):
    return f"{v:.2f}"


def add_poly(root, points, fill):
    if len(points) < 3:
        return
    d = 'M ' + ' L '.join(f"{fmt(x)} {fmt(y)}" for x, y in points) + ' Z'
    ET.SubElement(root, f'{{{NS}}}path',
                  {'d': d, 'fill': fill, 'fill-rule': 'evenodd'})


def add_subpaths(root, subpaths, fill):
    if len(subpaths) < 3:
        return
    d = ''
    for sub in subpaths:
        if len(sub) < 3:
            continue
        d += 'M ' + ' L '.join(f"{fmt(x)} {fmt(y)}" for x, y in sub) + ' Z '
    if d:
        ET.SubElement(root, f'{{{NS}}}path',
                      {'d': d.strip(), 'fill': fill, 'fill-rule': 'evenodd'})


def expand_poly(points, amt):
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        n = math.hypot(dx, dy) or 1.0
        out.append((x + dx / n * amt, y + dy / n * amt))
    return out


def outlined(root, points, fill, amt=1.2, outline='#000000'):
    add_poly(root, expand_poly(points, amt), outline)
    add_poly(root, points, fill)


def ellipse_poly(cx, cy, rx, ry, n=18):
    return [(cx + rx * math.cos(2 * math.pi * k / n),
             cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def disc(root, cx, cy, r, fill):
    add_poly(root, ellipse_poly(cx, cy, r, r, 12), fill)


def centerline_offsets(points, widths):
    """Polygone ruban autour d'une polyligne (widths par point, effilé)."""
    left, right = [], []
    n = len(points)
    for i, (x, y) in enumerate(points):
        if i == 0:
            dx, dy = points[1][0] - x, points[1][1] - y
        elif i == n - 1:
            dx, dy = x - points[i - 1][0], y - points[i - 1][1]
        else:
            dx, dy = points[i + 1][0] - points[i - 1][0], points[i + 1][1] - points[i - 1][1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        w = widths[i] / 2
        left.append((x + nx * w, y + ny * w))
        right.append((x - nx * w, y - ny * w))
    return left + right[::-1]


def ribbon(root, points, width, fill, taper=True):
    if taper and len(points) > 2:
        widths = [width * (0.35 + 0.65 * math.sin(math.pi * (i + 0.5) / len(points)))
                  for i in range(len(points))]
        # garde des extrémités lisibles
        widths[0] = width * 0.55
        widths[-1] = width * 0.55
    else:
        widths = [width] * len(points)
    add_poly(root, centerline_offsets(points, widths), fill)


def clip_half(pts, axis, val, keep_le):
    """Clip Sutherland–Hodgman d'un polygone (retourne la liste ordonnée)."""
    def inside(p):
        return p[axis] <= val if keep_le else p[axis] >= val
    def cross(p1, p2):
        t = (val - p1[axis]) / (p2[axis] - p1[axis])
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))
    out = []
    n = len(pts)
    for i in range(n):
        cur, prv = pts[i], pts[i - 1]
        ci, pi = inside(cur), inside(prv)
        if ci:
            if not pi:
                out.append(cross(prv, cur))
            out.append(cur)
        elif pi:
            out.append(cross(prv, cur))
    return out


def band_poly(pts, axis, a, b):
    """Morceau du polygone entre a et b le long de axis (0=x, 1=y)."""
    p = clip_half(pts, axis, b, True)
    p = clip_half(p, axis, a, False)
    return p


def smooth_poly(points, subdiv=3):
    """Adoucit une polyligne fermée par sous-division quadratique."""
    out = []
    n = len(points)
    for i in range(n):
        x0, y0 = points[i]
        x1, y1 = points[(i + 1) % n]
        cx, cy = points[(i + 2) % n] if False else (x0, y0)
        out.append((x0, y0))
    return out


def star_poly(cx, cy, r_out, r_in, spikes=12):
    pts = []
    for k in range(spikes * 2):
        r = r_out if k % 2 == 0 else r_in
        a = 2 * math.pi * k / (spikes * 2) - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def catmull(points, samples_per=6, closed=True):
    """Courbe douce (Catmull-Rom) échantillonnée à travers les points."""
    pts = list(points)
    if closed:
        ext = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        ext = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(samples_per):
            t = s / samples_per
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out


# ----------------------------------------------------------------------
# Palette Toji (constantes)
# ----------------------------------------------------------------------
SKIN = '#ce8866'
SKIN_SH = '#a46251'
SKIN_HI = '#dda07a'
HAIR_M = '#17181d'
HAIR_S = '#262a33'
HAIR_L = '#3d414d'
TEE = '#26282f'
TEE_D = '#17181d'
TEE_L = '#33363e'
SEAM = '#121317'
PANT = '#f0ede6'
PANT_S = '#d9d6ce'
PANT_D = '#bcb8b0'
SHOE = '#1e1f24'
GAUNT = '#33291f'
GAUNT_D = '#1c1712'
GAUNT_L = '#57493a'
BRASS = '#97876c'
WINE = '#4a1d24'
WINE_L = '#5e2830'
SCAR_C = '#8a4f3d'


def new_root(W, H):
    return ET.Element(f'{{{NS}}}svg',
                      {'width': f'{W:g}px', 'height': f'{H:g}px'})


def fill_union(root, paths, fill, outline_amt=0.7):
    """Remplit l'union de tous les sous-contours noirs de la base
    (la silhouette externe n'est pas toujours le plus gros sous-contour)."""
    # union de TOUS les contours peints de la pièce (pas seulement les
    # noirs : certaines plaques de la base n'ont pas de contour noir et
    # laisseraient un trou transparent)
    subs = []
    for _fill, ss in paths:
        for s in ss:
            if len(s) < 3:
                continue
            bb0 = bbox_of(s)
            if (bb0[1] - bb0[0]) * (bb0[3] - bb0[2]) < 2.0:
                continue
            subs.append(s)
    if not subs:
        return [], None
    for s in subs:
        add_poly(root, expand_poly(s, outline_amt), '#000000')
    for s in subs:
        add_poly(root, s, fill)
    bb = bbox_of([p for s in subs for p in s])
    return subs, bb


def band_union(root, subs, axis, a, b, fill):
    for s in subs:
        p = band_poly(s, axis, a, b)
        if len(p) >= 3:
            add_poly(root, p, fill)


# ----------------------------------------------------------------------
# VISAGE
# ----------------------------------------------------------------------
def author_jaw(root, W, H):
    outline = [(9, 12), (18, 4), (32, 3), (43, 9), (49, 20), (50, 32),
               (46, 43), (42, 50), (38, 56), (30, 59), (22, 59), (15, 55),
               (9, 47), (5, 35), (4, 22)]
    pts = catmull(outline, 2, closed=True)
    outlined(root, pts, SKIN, amt=1.2)
    # ombre du cou (bas gauche) puis ombre sous la mâchoire
    add_poly(root, [(5, 35), (9, 47), (16, 55), (15, 44), (8, 40)], '#8a5a44')
    add_poly(root, [(9, 47), (16, 55), (24, 59), (33, 58), (40, 53),
                    (35, 49), (24, 52), (15, 48)], SKIN_SH)
    # reflet de pommette
    add_poly(root, ellipse_poly(37, 26, 7, 5, 12), SKIN_HI)


def almond(cx, cy, w, h, slant=0.0, n=10):
    """Amande d'œil : arc supérieur + arc inférieur, pointes latérales."""
    up, lo = [], []
    for i in range(n + 1):
        t = i / n
        x = cx - w / 2 + w * t
        up.append((x, cy - (h / 2) * math.sin(math.pi * t) ** 0.9 + slant * (x - cx)))
    for i in range(n, -1, -1):
        t = i / n
        x = cx - w / 2 + w * t
        lo.append((x, cy + (h * 0.40) * math.sin(math.pi * t) ** 0.9 + slant * (x - cx)))
    return up, lo


def author_eye(root, cx, cy, w, h, lid_frac, slant, iris_dx, iris_dy, brow_slope):
    up, lo = almond(cx, cy, w, h, slant)
    outline = expand_poly(up + lo, 1.1)
    add_poly(root, outline, '#000000')
    add_poly(root, up + lo, '#d9d2c2')                       # sclère
    # iris presque noir
    ix, iy = cx + iris_dx, cy + h * 0.10 + iris_dy
    add_poly(root, ellipse_poly(ix, iy, w * 0.225, h * 0.45, 14), '#000000')
    add_poly(root, ellipse_poly(ix, iy, w * 0.20, h * 0.40, 14), '#14161c')
    # paupière lourde : portion de l'amande au-dessus de la ligne de lid
    lid_base_y = cy - h / 2 + lid_frac * h * 0.62
    lid_pts = []
    for i in range(11):
        t = 0.06 + 0.88 * i / 10
        x = cx - w / 2 + w * t
        y = lid_base_y + slant * (x - cx) + 0.9 * math.sin(math.pi * t)
        lid_pts.append((x, y))
    add_poly(root, up + lid_pts[::-1], '#101114')
    # reflet dans l'iris (sous la paupière)
    disc(root, ix + w * 0.06, iy + h * 0.10, max(0.55, h * 0.06), '#f4f1ea')
    # sourcil
    bx0, bx1 = cx - w * 0.58, cx + w * 0.58
    by = cy - h * 0.62
    if cx < 20:   # œil gauche : l'intérieur est à droite
        brow = [(bx0, by - 0.4), (cx, by - h * 0.08), (bx1, by + brow_slope)]
    else:         # œil droit : l'intérieur est à gauche
        brow = [(bx1, by - 0.4), (cx, by - h * 0.08), (bx0, by + brow_slope)]
    ribbon(root, brow, 1.9, '#1c1d22')


def author_eyes_piece(root, W, H, cid, paths):
    # (front : transparent — la mâchoire derrière fournit la peau)
    # centres des yeux déduits des iris de la base
    iris_subs = []
    for fill, subs in paths:
        if fill == '#171e3e':
            iris_subs.extend([s for s in subs if len(s) >= 8])
    centers = []
    for s in iris_subs:
        bb = bbox_of(s)
        centers.append(((bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2))
    centers = sorted(centers)
    if len(centers) < 2:
        centers = [(W * 0.19, H * 0.52), (W * 0.79, H * 0.52)]
    (lx, ly), (rx, ry) = centers[0], centers[-1]
    lx, rx = lx + 2.2, rx - 2.2   # yeux moins écartés que la base Val
    ly = min(ly, H * 0.55); ry = min(ry, H * 0.55)
    P = {
        # cid: (w,h,lid,slantL,slantR,iris_dx,iris_dy,brow_slope)
        1151: (13.5, 5.4, 0.66, 0.02, -0.02, 0.0, 0.0, 1.2),    # défaut calme tranchant
        1123: (13.5, 5.2, 0.78, 0.085, -0.085, 0.0, 0.0, 3.4),  # angry
        1011: (13.5, 5.4, 0.62, 0.01, -0.01, 2.0, 0.0, 1.0),    # turn (regard latéral)
        1095: (13.5, 5.4, 0.88, 0.0, 0.0, 0.0, 1.2, 0.4),       # down
    }
    if cid in (1039, 1067):
        # yeux plissés >< (KO / Hit)
        for cx, cy, apex in [(lx, ly, 1), (rx, ry, -1)]:
            w, h = 12.0, 7.0
            if cid == 1039:
                ribbon(root, [(cx - apex * w * 0.42, cy - h / 2),
                              (cx + apex * w * 0.18, cy),
                              (cx - apex * w * 0.42, cy + h / 2)], 2.6, '#101114', taper=False)
                ribbon(root, [(cx - w * 0.55, cy - h * 0.95), (cx, cy - h * 0.75),
                              (cx + w * 0.55, cy - h * 0.95)], 1.8, '#1c1d22')
            else:
                ribbon(root, [(cx - apex * w * 0.40, cy - h * 0.42),
                              (cx, cy + h * 0.30),
                              (cx + apex * w * 0.40, cy - h * 0.42)], 2.4, '#101114', taper=False)
                ribbon(root, [(cx - w * 0.55, cy - h * 0.80), (cx, cy - h * 1.02),
                              (cx + w * 0.55, cy - h * 0.80)], 1.8, '#1c1d22')
        return
    w, h, lid, sl, sr, idx, idy, bs = P[cid]
    author_eye(root, lx, ly, w, h, lid, sl, idx, idy, bs)
    author_eye(root, rx, ry, w, h, lid, sr, idx, idy, bs)


def scar_slash(root, x, y, length):
    sx, sy = x, y
    dx, dy = 0.80 * length, 0.60 * length
    px, py = -0.60, 0.80
    t = 1.15
    add_poly(root, [(sx + px * t / 2, sy + py * t / 2),
                    (sx + dx + px * t * 0.10, sy + dy + py * t * 0.10),
                    (sx + dx - px * t * 0.10, sy + dy - py * t * 0.10),
                    (sx - px * t / 2, sy - py * t / 2)], SCAR_C)


def author_mouth(root, W, H, cid):
    if cid == 931:  # bouche par défaut : ligne fine, léger sourire sournois
        ribbon(root, [(2.5, 1.9), (8, 2.4), (14, 2.0), (18.6, 1.1)], 1.6, '#101114')
        scar_slash(root, 18.2, 1.3, 3.0)
    elif cid == 851:  # sourire : smirk asymétrique + liseré de dents
        ribbon(root, [(2, 3.4), (9, 5.8), (16, 4.9), (20.2, 2.7)], 3.0, '#101114')
        add_poly(root, [(11, 5.4), (17, 4.2), (16.4, 5.3), (11.6, 6.1)], '#f4f1ea')
        scar_slash(root, 19.9, 2.9, 3.4)
    elif cid == 833:  # cri de guerre : bouche ouverte, dents + langue
        interior = [(3, 4), (8, 2.2), (16, 2.4), (21, 3.6), (20, 8),
                    (14, 10.4), (7, 9.6), (3.6, 7)]
        interior = catmull(interior, 3, closed=True)
        outlined(root, interior, '#2a1418', amt=1.3)
        add_poly(root, [(4.5, 3.4), (9, 2.0), (15.5, 2.2), (19.5, 3.4),
                        (19, 5.2), (10, 4.4), (5, 5.4)], '#f4f1ea')
        add_poly(root, [(7, 8.6), (12, 7.5), (16, 8.2), (15, 10.0), (8, 10.2)],
                 '#b98a9f')
        scar_slash(root, 20.6, 3.8, 3.2)
    elif cid == 867:  # KO : bouche ondulée crispée
        ribbon(root, [(1.5, 1.0), (4, 0.45), (7, 1.35), (10, 0.55), (12.2, 1.0)],
               1.25, '#101114', taper=False)
        scar_slash(root, 12.0, 1.0, 2.6)
    elif cid == 885:  # hit : dents serrées
        rect = [(3, 1.2), (18, 1.0), (19, 3), (18, 5.2), (4, 5.4), (2.4, 3)]
        outlined(root, rect, '#f4f1ea', amt=1.2)
        ribbon(root, [(8.5, 1.3), (8.5, 5.2)], 1.1, '#101114', taper=False)
        ribbon(root, [(13.5, 1.2), (13.5, 5.2)], 1.1, '#101114', taper=False)
        ribbon(root, [(2.8, 3.1), (18.6, 3.1)], 1.1, '#101114', taper=False)
        scar_slash(root, 18.6, 2.6, 3.0)
    elif cid == 903:  # growl : dents du haut, grognement
        teeth = [(1.5, 1.7), (4, 0.8), (6.5, 1.8), (9, 0.8), (11.5, 1.8),
                 (14, 0.9), (16.3, 1.6), (16, 2.6), (10, 3.0), (4, 2.7)]
        outlined(root, teeth, '#f4f1ea', amt=0.9)
        scar_slash(root, 16.1, 1.7, 2.8)
    elif cid == 918:  # blow : petit "o"
        add_poly(root, ellipse_poly(3.3, 5.2, 2.3, 3.1, 16), '#101114')
        add_poly(root, ellipse_poly(3.3, 5.4, 1.35, 2.0, 14), '#4a2a22')
        disc(root, 2.6, 3.7, 0.7, '#d8c8b8')
        scar_slash(root, 5.3, 5.0, 2.4)


# ----------------------------------------------------------------------
# CHEVEUX + VER
# ----------------------------------------------------------------------
WORM_BODY = '#7b4fa6'
WORM_DARK = '#5f3a85'
WORM_HEAD = '#8a5bb5'
WORM_LIGHT = '#9a6fc4'


def add_worm(root):
    body = [(22, 90.0), (32, 86.8), (44, 87.2), (54, 89.0), (60, 91.0),
            (60, 96.5), (52, 97.5), (42, 96.8), (31, 95.8), (22, 95.5)]
    outlined(root, body, WORM_BODY, amt=1.3)
    add_poly(root, [(30, 88.8), (44, 88.7), (46, 90.1), (32, 90.2)], WORM_LIGHT)
    for quad in [(31.8, 87.1), (34.2, 87.0), (35.7, 95.7), (33.3, 95.9)], \
                [(39.8, 87.2), (42.2, 87.3), (43.7, 96.7), (41.3, 96.6)], \
                [(47.8, 88.1), (50.2, 88.5), (51.7, 97.3), (49.3, 97.0)]:
        add_poly(root, quad, WORM_DARK)
    tail = [(22, 89.5), (16.5, 92.5), (22, 95.8)]
    outlined(root, tail, WORM_BODY, amt=1.2)
    head = ellipse_poly(64.5, 93.8, 8.6, 6.6, 18)
    outlined(root, head, WORM_HEAD, amt=1.2)
    for horn in [(60, 88.7), (61.6, 86.7), (62.7, 88.9)], \
                [(64.6, 88.3), (66.1, 86.6), (66.9, 88.7)]:
        add_poly(root, horn, '#6a4394')
    disc(root, 67.4, 92.2, 1.4, '#150a22')
    add_poly(root, [(68.8, 94.8), (70.3, 95.7), (69.7, 96.7), (68.4, 95.9)],
             '#3a2260')


def author_hair_front(root, paths):
    # oreille reprise de la base (même position), sous les cheveux
    for fill, subs in paths:
        if fill == '#a46251':
            add_subpaths(root, subs, SKIN_SH)
    main = [(10, 84), (8, 70), (11, 63), (11, 52), (15, 44), (12, 33),
            (17, 28), (15, 18), (23, 24), (25, 12), (33, 18), (38, 9),
            (46, 15), (54, 9), (60, 15), (68, 11), (73, 18), (79, 23),
            (77, 33), (81, 41), (78, 50), (80, 60), (76, 68), (75, 80),
            (72, 87), (68, 72), (66, 52), (60, 60), (55, 50), (49, 61),
            (44, 49), (39, 59), (34, 48), (29, 56), (25, 47), (20, 54),
            (16, 66), (13, 76)]
    outlined(root, main, HAIR_M, amt=1.3)
    # ombre sous la frange (suit le zigzag, décalée vers le haut)
    fringe = [(66, 52), (60, 60), (55, 50), (49, 61), (44, 49), (39, 59),
              (34, 48), (29, 56), (25, 47), (20, 54)]
    ribbon(root, [(x, y - 6) for x, y in fringe], 4.5, HAIR_S, taper=False)
    # ombre latérale droite
    add_poly(root, [(74, 30), (81, 42), (79, 62), (73, 52), (72, 38)], HAIR_S)
    # pointes longues séparées sur le front
    for tri in [(33, 42), (38, 42), (35, 63)], [(50, 44), (55, 44), (53, 65)], \
               [(64, 40), (68, 41), (67, 60)]:
        outlined(root, tri, HAIR_M, amt=1.0)
    # mèche latérale sur l'oreille
    outlined(root, [(14, 48), (22, 52), (20, 72), (15, 64)], HAIR_M, amt=1.0)
    # reflets sur les pointes de la couronne
    for tri in [(25, 12), (27.5, 11.5), (29, 18)], [(45, 8), (47.5, 7.5), (49, 14)], \
               [(63, 10), (65.5, 9.5), (67, 16)]:
        add_poly(root, tri, HAIR_L)
    add_worm(root)


def author_hair_back(root, paths):
    # peaux latérales reprises de la base (oreilles/cou), sous les cheveux
    for fill, subs in paths:
        if fill in ('#a46251', '#ce8866'):
            add_subpaths(root, subs, SKIN if fill == '#ce8866' else SKIN_SH)
    main = [(14, 88), (10, 74), (14, 66), (8, 54), (12, 44), (9, 32),
            (16, 24), (15, 12), (24, 16), (30, 6), (40, 13), (48, 5),
            (55, 13), (63, 7), (68, 16), (76, 22), (73, 33), (79, 42),
            (75, 54), (80, 64), (74, 76), (76, 86), (68, 80), (60, 90),
            (52, 81), (44, 91), (36, 82), (28, 90), (20, 82)]
    outlined(root, main, HAIR_M, amt=1.3)
    # ombres : nuque et côté droit
    ribbon(root, [(20, 82), (28, 90), (36, 82), (44, 91), (52, 81), (60, 90),
                  (68, 80)], 4.5, HAIR_S, taper=False)
    add_poly(root, [(66, 20), (74, 30), (72, 52), (66, 40)], HAIR_S)
    for tri in [(31, 10), (33.5, 9.5), (35, 16)], [(53, 9), (55.5, 8.5), (57, 15)]:
        add_poly(root, tri, HAIR_L)


# ----------------------------------------------------------------------
# TORSE / BRAS
# ----------------------------------------------------------------------
def author_torso2(root, paths):
    subs, bb = fill_union(root, paths, TEE)
    if not subs:
        return
    x0, x1, y0, y1 = bb
    band_union(root, subs, 1, y1 - (y1 - y0) * 0.18, y1 + 1, TEE_D)
    band_union(root, subs, 1, y0 - 1, y0 + (y1 - y0) * 0.10, '#1b1c21')
    cx = (x0 + x1) / 2
    ribbon(root, [(cx - 4, y0 + 4), (cx - 5, (y0 + y1) / 2), (cx - 4, y1 - 5)], 1.8, SEAM)
    ribbon(root, [(cx + 4.5, y0 + 5), (cx + 5.5, (y0 + y1) / 2), (cx + 4.5, y1 - 6)], 1.8, SEAM)
    ribbon(root, [(x0 + 3, y0 + 6), (x0 + 5, y0 + 16)], 1.4, TEE_L)


def author_torso_panel(root, paths, cid):
    subs, bb = fill_union(root, paths, TEE if cid == 737 else '#1f2026')
    if not subs:
        return
    dbb = fill_bbox(paths, {'#36f4fe'})
    if dbb:
        dcx, dcy = (dbb[0] + dbb[1]) / 2, (dbb[2] + dbb[3]) / 2
        dr = max((dbb[1] - dbb[0]) / 2, (dbb[3] - dbb[2]) / 2) + 1.8
        disc(root, dcx, dcy, dr, '#141519' if cid == 737 else '#17181d')
    x0, x1, y0, y1 = bb
    cx = (x0 + x1) / 2
    ribbon(root, [(cx, y0 + 2), (cx - 1, (y0 + y1) / 2), (cx, y1 - 3)], 1.8, SEAM)
    if cid == 705:
        ribbon(root, [(x0 + 5, y0 + 5), (x0 + 6, y1 - 6)], 1.6, SEAM)
        ribbon(root, [(x1 - 5, y0 + 5), (x1 - 6, y1 - 6)], 1.6, SEAM)
    else:
        ribbon(root, [(x0 + 4, y0 + 6), (cx - 5, (y0 + y1) / 2 + 3)], 1.6, SEAM)
        ribbon(root, [(x1 - 4, y0 + 6), (cx + 5, (y0 + y1) / 2 + 3)], 1.6, SEAM)
    band_union(root, subs, 1, y1 - (y1 - y0) * 0.14, y1 + 1, TEE_D)


def author_shoulder(root):
    pts = []
    for k in range(16):
        a = 2 * math.pi * k / 16
        x = 11.2 + 10.4 * math.cos(a)
        y = 8.6 + 7.4 * math.sin(a) * (0.9 if math.sin(a) > 0 else 1.05)
        pts.append((x, y))
    outlined(root, pts, '#23252b', amt=1.2)
    ribbon(root, [(3.5, 12.5), (11, 14.6), (18.5, 12.0)], 1.7, SEAM)
    ribbon(root, [(4.5, 4.5), (9, 2.6), (14, 3.2)], 1.5, TEE_L)


def author_arm1(root, paths):
    bb = fill_bbox(paths, {'#000000'}) or (1.5, 13.1, 0.3, 36.2)
    x0, x1, y0, y1 = bb
    cx = (x0 + x1) / 2
    outline = [(cx - (x1 - x0) / 2 + 1.2, y0 + 2.5), (cx - 1.5, y0 + 0.3),
               (cx + (x1 - x0) / 2 - 1.2, y0 + 2.5), (x1 - 0.6, y0 + 7),
               (x1 - 1.4, y0 + (y1 - y0) * 0.45), (x1 - 2.4, y1 - 4),
               (cx + (x1 - x0) / 2 - 3.2, y1 - 0.5), (cx - (x1 - x0) / 2 + 3.2, y1 - 0.5),
               (x0 + 2.4, y1 - 4), (x0 + 1.4, y0 + (y1 - y0) * 0.45), (x0 + 0.6, y0 + 7)]
    pts = catmull(outline, 4, closed=True)
    outlined(root, pts, SKIN, amt=1.2)
    cut = y0 + (y1 - y0) * 0.56
    add_poly(root, band_poly(pts, 1, y0 - 1, cut), '#23252b')
    add_poly(root, band_poly(pts, 1, cut - 2.6, cut + 0.4), '#101114')
    ribbon(root, [(cx - 2, y0 + 4), (cx - 2.6, cut - 5)], 1.4, SEAM)


def author_forearm(root, paths, W, H):
    bb = fill_bbox(paths, {'#000000'}) or (0, W, 0, H)
    x0, x1, y0, y1 = bb
    band = fill_bbox(paths, {'#151f40', '#3d4772'})
    bx0, bx1 = (band[0], band[1]) if band else (x0 + (x1 - x0) * 0.62, x1)
    def P(fx, fy):
        return (x0 + (x1 - x0) * fx, y0 + (y1 - y0) * fy)
    outline = [P(0.03, 0.32), P(0.10, 0.10), P(0.36, 0.03), P(0.70, 0.09),
               P(0.96, 0.27), P(1.0, 0.50), P(0.96, 0.73), P(0.68, 0.89),
               P(0.34, 0.98), P(0.09, 0.89), P(0.01, 0.62)]
    pts = catmull(outline, 5, closed=True)
    outlined(root, pts, SKIN, amt=1.2)
    hgt = y1 - y0
    ribbon(root, [(x0 + 3, y1 - hgt * 0.16), ((x0 + x1) / 2, y1 - hgt * 0.22),
                  (x1 - 4, y1 - hgt * 0.30)], 3.2, '#b57a5e', taper=False)
    ribbon(root, [(x0 + 4, y0 + hgt * 0.20), ((x0 + x1) / 2, y0 + hgt * 0.14)],
           2.2, '#e0a27c')
    add_poly(root, band_poly(pts, 0, bx0, x1 + 1), '#241a14')
    ribbon(root, [(bx0 + 0.6, y0 + hgt * 0.15), (bx0 + 0.6, y1 - hgt * 0.15)],
           1.4, '#120d0a', taper=False)
    for f in (0.3, 0.52, 0.74):
        cx = bx0 + (bx1 - bx0) * f
        disc(root, cx, (y0 + y1) / 2, 2.1, '#000000')
        disc(root, cx, (y0 + y1) / 2, 1.45, BRASS)


# ----------------------------------------------------------------------
# BAS : pantalon blanc, tibias, chaussures
# ----------------------------------------------------------------------
def author_waist(root):
    outline = [(4, 3), (10, 1.2), (17, 1.4), (22, 3.5), (24.5, 8),
               (24, 14), (20, 18.5), (13, 20.3), (6, 19), (2.2, 14), (1.8, 7)]
    pts = catmull(outline, 4, closed=True)
    outlined(root, pts, PANT, amt=1.2)
    add_poly(root, band_poly(pts, 1, 0.5, 6.8), '#17181d')          # ceinture
    for lx in (5.5, 13.3, 21.0):                                      # passant
        add_poly(root, [(lx - 0.9, 2.2), (lx + 0.9, 2.2), (lx + 0.9, 7.2),
                        (lx - 0.9, 7.2)], '#0c0d10')
    disc(root, 13.3, 9.3, 1.15, '#0c0d10')                            # bouton
    disc(root, 13.3, 9.3, 0.65, PANT_D)
    ribbon(root, [(13.3, 10.6), (13.3, 15.5)], 1.5, PANT_D, taper=False)  # braguette
    ribbon(root, [(4.5, 7.5), (7.5, 11.5), (7.0, 14.5)], 1.3, PANT_S)     # poche G
    ribbon(root, [(22.2, 7.5), (19.2, 11.5), (19.7, 14.5)], 1.3, PANT_S)  # poche D
    ribbon(root, [(8, 8), (8, 17)], 1.3, PANT_S)                          # plis
    ribbon(root, [(18.7, 8), (18.7, 17)], 1.3, PANT_S)


def author_leg(root):
    outline = [(3, 1), (13, 1), (16, 5), (15.5, 14), (14, 24), (11, 30),
               (6, 31), (3.5, 25), (2.5, 12)]
    pts = catmull(outline, 4, closed=True)
    outlined(root, pts, PANT, amt=1.2)
    add_poly(root, ellipse_poly(9.2, 20.5, 4.6, 5.2, 14), '#e0ddd4')  # genou
    ribbon(root, [(6, 6), (5.5, 22)], 1.3, '#e0ddd4')
    ribbon(root, [(11.5, 6), (12, 22)], 1.3, '#e0ddd4')
    add_poly(root, band_poly(pts, 1, 28.5, 32), '#e6e3da')            # ourlet bas


def author_shin(root, paths):
    subs, bb = fill_union(root, paths, PANT, outline_amt=0.3)
    if not subs:
        return
    x0, x1, y0, y1 = bb
    band_union(root, subs, 0, x1 - (x1 - x0) * 0.22, x1 + 1, '#e4e1da')
    for f in (0.38, 0.60):
        fx = x0 + (x1 - x0) * f
        ribbon(root, [(fx, y0 + 7), (fx + 1.0, (y0 + y1) / 2), (fx - 0.5, y1 - 13)],
               1.5, '#e0ddd4')
    disc_bb = fill_bbox(paths, {'#36f4fe'})
    if disc_bb:
        cxk, cyk = (disc_bb[0] + disc_bb[1]) / 2, (disc_bb[2] + disc_bb[3]) / 2
        add_poly(root, ellipse_poly(cxk, cyk, 3.6, 3.0, 12), '#ddd9cf')
    else:
        add_poly(root, ellipse_poly((x0 + x1) / 2, y0 + 5, 4.2, 3.2, 12), '#ddd9cf')
    band_union(root, subs, 1, y1 - 6.5, y1 + 1, '#e6e3da')


def author_foot(root, paths):
    subs, bb = fill_union(root, paths, SHOE)
    if not subs:
        return
    x0, x1, y0, y1 = bb
    band_union(root, subs, 1, y1 - (y1 - y0) * 0.30, y1 + 1, '#0b0c0e')
    band_union(root, subs, 0, x1 - (x1 - x0) * 0.34, x1 + 1, '#2a2c33')
    ribbon(root, [(x0 + (x1 - x0) * 0.30, y0 + 2.5), (x0 + (x1 - x0) * 0.42, (y0 + y1) / 2)],
           1.5, '#3a3d45')
    ribbon(root, [(x0 + (x1 - x0) * 0.48, y0 + 2.5), (x0 + (x1 - x0) * 0.58, (y0 + y1) / 2)],
           1.5, '#3a3d45')


# ----------------------------------------------------------------------
# GANTS (silhouette de pose conservée, dessin refait)
# ----------------------------------------------------------------------
def author_glove(root, paths, W, H):
    subs, bb = fill_union(root, paths, GAUNT, outline_amt=0.6)
    if not subs:
        return
    x0, x1, y0, y1 = bb
    axis = 0 if (x1 - x0) >= (y1 - y0) else 1
    lo, hi = (x0, x1) if axis == 0 else (y0, y1)
    span = hi - lo
    band_union(root, subs, axis, lo + span * 0.06, lo + span * 0.30, '#453627')
    for a, b in [(0.34, 0.47), (0.54, 0.67), (0.74, 0.87)]:
        band_union(root, subs, axis, lo + span * a, lo + span * b, GAUNT_D)
    if axis == 0:
        ribbon(root, [(x0 + 3, (y0 + y1) / 2), (x1 - 3, (y0 + y1) / 2)], 2.0, GAUNT_L)
    else:
        ribbon(root, [((x0 + x1) / 2, y0 + 3), ((x0 + x1) / 2, y1 - 3)], 2.0, GAUNT_L)
    dbb = fill_bbox(paths, {'#36f4fe', '#b3fbff'})
    if dbb:
        cx, cy = (dbb[0] + dbb[1]) / 2, (dbb[2] + dbb[3]) / 2
        r = max(2.0, min((dbb[1] - dbb[0]) / 2, (dbb[3] - dbb[2]) / 2))
        disc(root, cx, cy, r + 0.9, '#000000')
        disc(root, cx, cy, r, WINE)
        disc(root, cx - r * 0.25, cy - r * 0.25, r * 0.45, WINE_L)


def author_bare_hand(root, paths, W, H):
    subs, bb = fill_union(root, paths, '#eab086')
    if not subs:
        return
    x0, x1, y0, y1 = bb
    sleeve = fill_bbox(paths, {'#54abeb', '#bffffc'})
    if sleeve:
        axis = 0 if (sleeve[1] - sleeve[0]) >= (sleeve[3] - sleeve[2]) else 1
        a, b = (sleeve[0], sleeve[1]) if axis == 0 else (sleeve[2], sleeve[3])
        band_union(root, subs, axis, a, b, '#23252b')
    band_union(root, subs, 1, y1 - (y1 - y0) * 0.25, y1 + 1, '#d98d5f')


# ----------------------------------------------------------------------
# KATANA (repris de la v1)
# ----------------------------------------------------------------------
def add_katana(root, cx0, guard_y, handle_end, pompom_c, bend, blade_w):
    tip_y = 4.0
    n = 24
    left, right = [], []
    for k in range(n + 1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        left.append((cx - hw, y))
        right.append((cx + hw, y))
    blade = left + right[::-1]
    add_poly(root, expand_poly(blade, 1.2), '#000000')
    add_poly(root, [(x, y + 1.2) for x, y in blade], '#ccd1d6')
    def strip(off_a, off_b):
        pts = []
        for k in range(n + 1):
            t = k / n
            cx = cx0 + bend * (t ** 1.6)
            y = guard_y - t * (guard_y - tip_y)
            hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
            pts.append((cx - hw + off_a, y + 1.2))
        for k in range(n, -1, -1):
            t = k / n
            cx = cx0 + bend * (t ** 1.6)
            y = guard_y - t * (guard_y - tip_y)
            hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
            pts.append((cx - hw + off_b, y + 1.2))
        return pts
    add_poly(root, strip(1.2, 3.0), '#8f979e')                   # dos
    edge = []
    for k in range(n + 1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        edge.append((cx + hw - 2.6, y + 1.2))
    for k in range(n, -1, -1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        edge.append((cx + hw - 1.1, y + 1.2))
    add_poly(root, edge, '#f2f4f5')                              # tranchant
    add_poly(root, ellipse_poly(cx0, guard_y + 1.0, 9.4, 3.4, 18), '#000000')
    add_poly(root, ellipse_poly(cx0, guard_y + 1.0, 8.5, 2.6, 18), '#33241a')
    hy0, hy1 = guard_y + 2.5, handle_end
    handle = [(cx0 - 4.4, hy0), (cx0 + 4.4, hy0), (cx0 + 3.8, hy1), (cx0 - 3.8, hy1)]
    add_poly(root, expand_poly(handle, 1.1), '#000000')
    add_poly(root, handle, '#2a1c16')
    span = (hy1 - hy0) / 4
    for i in range(4):
        ya = hy0 + span * i + 0.8
        yb = ya + span - 1.6
        add_poly(root, [(cx0 - 3.9, ya + 1.6), (cx0 + 3.9, ya),
                        (cx0 + 3.9, yb), (cx0 - 3.9, yb + 1.6)], '#4d3630')
    add_poly(root, [(cx0 - 3.8, hy1), (cx0 + 3.8, hy1),
                    (cx0 + 3.8, hy1 + 3.0), (cx0 - 3.8, hy1 + 3.0)], '#171310')
    px, py = pompom_c
    add_poly(root, star_poly(px, py, 9.6, 7.6, 12), '#000000')
    add_poly(root, star_poly(px, py, 8.2, 6.4, 12), '#f4f1e8')
    disc(root, px - 2.0, py + 2.2, 2.8, '#e3ddce')


SWORD_PARAMS = {
    1: dict(cx0=17.2, guard_y=85.0, handle_end=116.0, pompom_c=(17.2, 125.5),
            bend=5.5, blade_w=11.0),
    49: dict(cx0=17.7, guard_y=135.0, handle_end=166.0, pompom_c=(17.7, 176.0),
             bend=6.5, blade_w=11.5),
    96: dict(cx0=17.2, guard_y=132.0, handle_end=163.0, pompom_c=(17.2, 173.0),
             bend=6.5, blade_w=11.5),
}

GLOVE_CIDS = [1208, 1240, 1272, 1304, 1336, 1368, 1400, 1432, 1464, 1496,
              1528, 1560, 1592, 1624, 1656, 1688, 1720, 1752, 1784, 1816,
              1848, 1880, 1922, 1962, 2028, 2060, 2092, 2124, 2156, 2188,
              2220, 2252, 2284, 2316, 2348, 2380]

PARTIE = {
    1: 'a_WeaponSwordLand', 49: 'a_WeaponSwordAttack', 96: 'a_WeaponSword',
    948: 'a_HairBack', 980: 'a_Hair', 149: 'a_Jaw',
    1011: 'a_EyesTurn', 1039: 'a_EyesKO', 1067: 'a_EyesHit',
    1095: 'a_EyesDown', 1123: 'a_EyesAngry', 1151: 'a_Eyes',
    833: 'a_MouthWarCry', 851: 'a_MouthSmile', 867: 'a_MouthKO',
    885: 'a_MouthHit', 903: 'a_MouthGrowl', 918: 'a_MouthBlow', 931: 'a_Mouth',
    177: 'a_ForearmAway2', 209: 'a_ForearmAway', 241: 'a_Forearm2', 273: 'a_Forearm',
    641: 'a_Torso2Back', 673: 'a_Torso2', 705: 'a_Torso1Back', 737: 'a_Torso1',
    769: 'a_Shoulder1', 801: 'a_Arm1',
    496: 'a_Waist1', 527: 'a_Leg1',
    305: 'a_ShinSideStraight', 337: 'a_ShinSideBend', 369: 'a_ShinSide',
    401: 'a_ShinFrontAngle', 433: 'a_ShinBack', 465: 'a_Shin',
    559: 'a_Foot1Side', 609: 'a_Foot1', 2485: 'a_Foot1Bent',
    2513: 'main nue (fists)', 2514: 'main nue (fists)', 2547: 'main nue (fists)',
    2546: 'grille FX',
}
for c in GLOVE_CIDS:
    PARTIE[c] = 'gant (fists)'

LABEL = {}
for c in (1, 49, 96):
    LABEL[c] = 'katana redessiné (lame courbée, manche sombre, pompon blanc)'
LABEL[980] = 'cheveux redessinés + ver maudit au cou'
LABEL[948] = 'cheveux arrière redessinés'
LABEL[149] = 'mâchoire redessinée (anguleuse)'
for c in (1011, 1039, 1067, 1095, 1123, 1151):
    LABEL[c] = 'yeux redessinés façon Toji (étroits, paupières lourdes)'
for c in (833, 851, 867, 885, 903, 918, 931):
    LABEL[c] = 'bouche redessinée + cicatrice au coin'
for c in (177, 209, 241, 273):
    LABEL[c] = 'avant-bras redessiné + brassard à clous'
for c in (641, 673):
    LABEL[c] = 'torse t-shirt noir redessiné (plis)'
for c in (705, 737):
    LABEL[c] = 'torse noir redessiné (sans gadget)'
LABEL[769] = 'épaule t-shirt redessinée (ourlet de manche)'
LABEL[801] = 'bras : manche courte noire + peau'
LABEL[496] = 'taille pantalon blanc + ceinture + bouton + poches'
LABEL[527] = 'cuisse pantalon blanc redessinée'
for c in (305, 337, 369, 401, 433, 465):
    LABEL[c] = 'tibia : pantalon plissé + ourlet'
for c in (559, 609, 2485):
    LABEL[c] = 'chaussure noire redessinée (semelle, bout, lacets)'
for c in GLOVE_CIDS:
    LABEL[c] = 'brassard sombre redessiné (sangles, plaque)'
for c in (2513, 2514, 2547):
    LABEL[c] = 'main nue redessinée (manche noire)'
LABEL[2546] = 'copie conforme (grille FX)'


def build_piece(cid):
    W, H, paths = load_base(cid)
    root = new_root(W, H)
    if cid == 149:
        author_jaw(root, W, H)
    elif cid in (1011, 1039, 1067, 1095, 1123, 1151):
        author_eyes_piece(root, W, H, cid, paths)
    elif cid in (833, 851, 867, 885, 903, 918, 931):
        author_mouth(root, W, H, cid)
    elif cid == 980:
        author_hair_front(root, paths)
    elif cid == 948:
        author_hair_back(root, paths)
    elif cid in (641, 673):
        author_torso2(root, paths)
    elif cid in (705, 737):
        author_torso_panel(root, paths, cid)
    elif cid == 769:
        author_shoulder(root)
    elif cid == 801:
        author_arm1(root, paths)
    elif cid in (177, 209, 241, 273):
        author_forearm(root, paths, W, H)
    elif cid == 496:
        author_waist(root)
    elif cid == 527:
        author_leg(root)
    elif cid in (305, 337, 369, 401, 433, 465):
        author_shin(root, paths)
    elif cid in (559, 609, 2485):
        author_foot(root, paths)
    elif cid in GLOVE_CIDS:
        author_glove(root, paths, W, H)
    elif cid in (2513, 2514, 2547):
        author_bare_hand(root, paths, W, H)
    elif cid in SWORD_PARAMS:
        add_katana(root, **SWORD_PARAMS[cid])
    tree = ET.ElementTree(root)
    out = os.path.join(DST, f'{cid}.svg')
    tree.write(out, encoding='UTF-8', xml_declaration=True)
    return W, H


def main():
    os.makedirs(DST, exist_ok=True)
    for f in os.listdir(DST):
        if f.endswith('.svg'):
            os.remove(os.path.join(DST, f))
    src_files = sorted(int(f[:-4]) for f in os.listdir(SRC)
                       if f.endswith('.svg') and f[:-4].isdigit())
    rows = []
    for cid in src_files:
        if cid == 2546:
            shutil.copyfile(os.path.join(SRC, f'{cid}.svg'),
                            os.path.join(DST, f'{cid}.svg'))
            txt = open(os.path.join(SRC, f'{cid}.svg'), encoding='utf-8').read()
            m1 = re.search(r'width="([\d.]+)px"', txt)
            m2 = re.search(r'height="([\d.]+)px"', txt)
            W = float(m1.group(1)) if m1 else 0
            H = float(m2.group(1)) if m2 else 0
        else:
            W, H = build_piece(cid)
        rows.append([f'{cid}.svg', PARTIE.get(cid, ''), f'{W:g}', f'{H:g}',
                     LABEL.get(cid, '')])
        print(f"{cid}.svg OK")
    with open(os.path.join(DST, 'mapping.csv'), 'w', newline='', encoding='utf-8') as f:
        wr = csv.writer(f)
        wr.writerow(['fichier (TechnoNinja)', 'partie', 'width', 'height',
                     'adaptation'])
        wr.writerows(rows)
    print(f"\n{len(rows)} pièces écrites dans {DST}/")
    return 0


if __name__ == '__main__':
    sys.exit(main())
