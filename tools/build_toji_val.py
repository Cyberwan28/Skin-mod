#!/usr/bin/env python3
"""
Build TojiVal/ : adaptation du skin TechnoNinja de Val en Toji Fushiguro.

Point de départ : les 80 SVG exportés de Gfx_TechnoNinja.swf (dossier
TechnoNinja/). Pour chaque pièce :
  - recoloration par catégorie (les rôles de couleur de la base sont
    constants d'une pièce à l'autre : clairs #d0dddb/#fefefe, mi-teintes
    #889c9f/#687e82, marine sombre #151f40/#3d4772, accent cyan #36f4fe) ;
  - redessins géométriques là où la silhouette doit changer :
      * cheveux (980) : frange en pointes couvrant le front façon splash,
        mèche latérale droite, et VER MAUDIT violet sous le menton
        (tête à droite, segments, petite corne) ;
      * bouches (833/851/867/885/903/918/931) : cicatrice au coin droit ;
      * avant-bras (177/209/241/273) : rangée de clous sur la bande de
        brassard ;
      * ceinture (496) : bande noire + nœud ajoutés sur le pantalon blanc ;
      * épées (1/49/96) : katana courbé redessiné de zéro (lame acier,
        garde brun sombre, manche sombre à croisillons, pompon blanc).

Rendu final :
    python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal \
        Gfx_TechnoNinja_Toji.swf

Les géométries ajoutées sont écrites en coordonnées CANVAS (celles que
l'on voit dans le rendu de la pièce : 0..width, 0..height après transforms
<g>), comme éléments <path> directs de la racine : le parseur du build
les lit avec une transforme identité. Le build tolère le débordement
hors cadre d'origine (le ver dépasse de ~11 px sous le canevas cheveux).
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
# Catégories et noms de parties (réf. KizaruVal/mapping.csv)
# ----------------------------------------------------------------------
GLOVE_CIDS = [1208, 1240, 1272, 1304, 1336, 1368, 1400, 1432, 1464, 1496,
              1528, 1560, 1592, 1624, 1656, 1688, 1720, 1752, 1784, 1816,
              1848, 1880, 1922, 1962, 2028, 2060, 2092, 2124, 2156, 2188,
              2220, 2252, 2284, 2316, 2348, 2380]

CATEGORY = {}
for c in (1, 49, 96):
    CATEGORY[c] = 'sword'
for c in (948, 980):
    CATEGORY[c] = 'hair'
CATEGORY[149] = 'jaw'
for c in (1011, 1039, 1067, 1095, 1123, 1151):
    CATEGORY[c] = 'eye'
for c in (833, 851, 867, 885, 903, 918, 931):
    CATEGORY[c] = 'mouth'
for c in (177, 209, 241, 273):
    CATEGORY[c] = 'forearm'
for c in (641, 673, 705, 737, 769, 801):
    CATEGORY[c] = 'torso'
for c in (496, 527):
    CATEGORY[c] = 'pants'
for c in (305, 337, 369, 401, 433, 465):
    CATEGORY[c] = 'boots'
for c in (559, 609, 2485):
    CATEGORY[c] = 'feet'
for c in GLOVE_CIDS:
    CATEGORY[c] = 'gloves'
for c in (2513, 2514, 2547):
    CATEGORY[c] = 'bare_hands'
CATEGORY[2546] = 'other'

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

# ----------------------------------------------------------------------
# Palettes par catégorie (couleur de base -> couleur Toji)
# ----------------------------------------------------------------------
KEEP_BLACK = {'#000000': '#000000'}

PALETTES = {
    # T-shirt noir : les clairs technologiques deviennent des noirs doux,
    # l'accent cyan devient un gris éteint (aucun glow façon Toji).
    'torso': {
        **KEEP_BLACK,
        '#d0dddb': '#26282f', '#fefefe': '#3f424b', '#ffffff': '#3f424b',
        '#fefeff': '#3f424b', '#fbffff': '#34373f', '#cccccc': '#2e3138',
        '#889c9f': '#1a1c21', '#687e82': '#121317',
        '#151f40': '#0c0d10', '#3d4772': '#14161a',
        '#36f4fe': '#2b2e35', '#b3fbff': '#3f424b',
    },
    # Avant-bras nus (peau de Val) + brassard sombre (bandes marine).
    'forearm': {
        **KEEP_BLACK,
        '#d0dddb': '#cd8663', '#fefefe': '#e0a27c', '#ffffff': '#e0a27c',
        '#fbffff': '#e8b48f', '#cccccc': '#e8b48f',
        '#889c9f': '#a96a4f', '#687e82': '#96604a',
        '#151f40': '#241a14', '#3d4772': '#2e2119', '#36f4fe': '#241a14',
    },
    # Pantalon blanc ample.
    'pants': {
        **KEEP_BLACK,
        '#d0dddb': '#f3f1ec', '#fefefe': '#ffffff', '#ffffff': '#ffffff',
        '#fbffff': '#faf8f4', '#cccccc': '#cfccc4',
        '#889c9f': '#d5d2cb', '#687e82': '#bcb8b0', '#3d4772': '#c9c5bd',
        '#151f40': '#dcd9d3', '#36f4fe': '#a9a59c',
    },
    # Tibias : le pantalon blanc continue jusqu'à la chaussure ;
    # le rond cyan du genou devient un bouton gris sombre.
    'boots': {
        **KEEP_BLACK,
        '#d0dddb': '#f3f1ec', '#fefefe': '#ffffff', '#ffffff': '#ffffff',
        '#fbffff': '#faf8f4',
        '#889c9f': '#d5d2cb', '#687e82': '#bcb8b0', '#3d4772': '#c9c5bd',
        '#151f40': '#dcd9d3', '#36f4fe': '#6b675f',
    },
    # Chaussures noires.
    'feet': {
        **KEEP_BLACK,
        '#d0dddb': '#232429', '#fefefe': '#40434c', '#ffffff': '#40434c',
        '#fbffff': '#34373f',
        '#889c9f': '#17181d', '#687e82': '#101114',
        '#151f40': '#0b0c0e', '#36f4fe': '#232429',
    },
    # Gants -> brassards sombres cuir/métal usé ; le rond lumineux devient
    # une pierre bordeaux éteinte ; les couleurs de debug (#00ff00/#ff0000
    # présents dans quelques pièces) sont absorbées.
    'gloves': {
        **KEEP_BLACK,
        '#d0dddb': '#57493a', '#fefefe': '#7d6c58', '#ffffff': '#7d6c58',
        '#fefeff': '#7d6c58', '#fbffff': '#7d6c58', '#cccccc': '#66584a',
        '#e6e6e6': '#66584a',
        '#889c9f': '#2a231c', '#687e82': '#3d332a',
        '#151f40': '#1a1511', '#3d4772': '#261d16',
        '#36f4fe': '#5e2129', '#b3fbff': '#7a2f3a',
        '#00ff00': '#3d332a', '#ff0000': '#3d332a', '#72736c': '#3d332a',
        '#445861': '#2a231c', '#0f0f11': '#141210',
        '#999999': '#57493a', '#85888f': '#57493a',
    },
    # Cheveux noirs en désordre : masse principale quasi noire, ombres
    # bleutées sombres, reflets gris-bleu discrets façon splash.
    'hair': {
        **KEEP_BLACK,
        '#ebeff3': '#17181d', '#bac8d6': '#262a33', '#fefeff': '#3d414d',
        '#cccccc': '#262a33', '#151f40': '#101116',
        '#a46251': '#a46251', '#ce8866': '#ce8866',
    },
    # Mâchoire : peau conservée, l'ombre marine devient une ombre chaude.
    'jaw': {
        **KEEP_BLACK,
        '#151f40': '#3a2b23', '#ce8866': '#ce8866', '#a46251': '#a46251',
    },
    # Yeux : iris presque noirs (regard Toji), reste inchangé.
    'eye': {
        **KEEP_BLACK,
        '#171e3e': '#12141a', '#151f40': '#12141a',
        '#ffffff': '#ffffff', '#fbffff': '#fbffff',
        '#a46251': '#a46251', '#ce8866': '#ce8866', '#af839f': '#af839f',
    },
    # Bouches : inchangées (la cicatrice est ajoutée en géométrie).
    'mouth': {},
    # Mains nues : peau conservée, manches bleues -> noir t-shirt.
    'bare_hands': {
        **KEEP_BLACK,
        '#ffcc99': '#ffcc99', '#ff926c': '#ff926c',
        '#54abeb': '#23252b', '#bffffc': '#3d4048', '#070707': '#070707',
    },
    'sword': {},
    'other': {},
}

UNMAPPED = []


def fallback_color(hexcol, cid):
    """Couleur imprévue : désaturation vers le gris à luminance constante."""
    h = hexcol.lstrip('#')
    if len(h) == 8:
        h = h[:6]
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    k = 0.35
    r, g, b = (int(round(v * k + lum * (1 - k))) for v in (r, g, b))
    UNMAPPED.append((cid, hexcol))
    return '#%02x%02x%02x' % (r, g, b)


def remap_color(col, palette, cid):
    c = col.strip().lower()
    if c in ('none', 'transparent'):
        return col
    if c in palette:
        return palette[c]
    if palette:  # catégorie avec palette : fallback désaturé
        return fallback_color(c, cid)
    return col  # catégories 'mouth'/'sword'/'other' : inchangé


# ----------------------------------------------------------------------
# Géométrie : transforms et parsing (coordonnées canvas)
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
    """m2 après m1 (m1 appliqué d'abord)."""
    a, b, c, d, e, f = m1
    A, B, C, D, E, F = m2
    return (A * a + C * b, B * a + D * b, A * c + C * d, B * c + D * d,
            A * e + C * f + E, B * e + D * f + F)


def apply_affine(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def path_canvas_points(el, parent):
    """Points (canvas) échantillonnés de tous les sous-contours du path."""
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
    out = []
    for sub in subs:
        out.append([apply_affine(total, x, y) for x, y in sub])
    return out


def all_points_bbox(subs_list):
    xs, ys = [], []
    for subs in subs_list:
        for sub in subs:
            for x, y in sub:
                xs.append(x); ys.append(y)
    if not xs:
        return None
    return (min(xs), max(xs), min(ys), max(ys))


# ----------------------------------------------------------------------
# Auteurs de polygones (coordonnées canvas)
# ----------------------------------------------------------------------
def fmt(v):
    return f"{v:.2f}"


def add_poly(root, points, fill, opacity=None):
    d = 'M ' + ' L '.join(f"{fmt(x)} {fmt(y)}" for x, y in points) + ' Z'
    attrib = {'d': d, 'fill': fill, 'fill-rule': 'evenodd'}
    if opacity is not None:
        attrib['fill-opacity'] = str(opacity)
    return ET.SubElement(root, f'{{{NS}}}path', attrib)


def expand_poly(points, amt):
    """Déplace chaque point vers l'extérieur depuis le centroïde."""
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    out = []
    for x, y in points:
        dx, dy = x - cx, y - cy
        n = math.hypot(dx, dy) or 1.0
        out.append((x + dx / n * amt, y + dy / n * amt))
    return out


def ellipse_poly(cx, cy, rx, ry, n=16):
    return [(cx + rx * math.cos(2 * math.pi * k / n),
             cy + ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def star_poly(cx, cy, r_out, r_in, spikes=12):
    pts = []
    for k in range(spikes * 2):
        r = r_out if k % 2 == 0 else r_in
        a = 2 * math.pi * k / (spikes * 2) - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def outlined_poly(root, points, fill, outline_amt=1.3, outline='#000000'):
    add_poly(root, expand_poly(points, outline_amt), outline)
    add_poly(root, points, fill)


def disc(root, cx, cy, r, fill):
    add_poly(root, ellipse_poly(cx, cy, r, r, 12), fill)


# ----------------------------------------------------------------------
# Redessins spécifiques
# ----------------------------------------------------------------------
HAIR_MAIN = '#17181d'
HAIR_SHADE = '#262a33'
HAIR_LIGHT = '#3d414d'
WORM_BODY = '#7b4fa6'
WORM_DARK = '#5f3a85'
WORM_HEAD = '#8a5bb5'
WORM_LIGHT = '#9a6fc4'
SCAR = '#7c4234'
STUD = '#97876c'


def add_fringe_and_worm(root):
    """980 : frange en pointes + mèche latérale + ver maudit au cou."""
    # --- bande de frange (recouvre le front, pointes vers y~52-60 ;
    # l'oreille de la pièce est en y[52,73] -> ligne des yeux ~y62,
    # sourcils ~y54 : les pointes s'arrêtent juste au-dessus des yeux)
    band = [(25, 32), (38, 24), (55, 21), (70, 25), (78, 36), (79, 44),
            (75, 54), (69, 45), (65, 57), (59, 46), (54, 60), (48, 47),
            (43, 58), (37, 46), (32, 55), (28, 45), (24, 40)]
    outlined_poly(root, band, HAIR_MAIN, outline_amt=1.4)
    # reflets discrets dans la frange (teinte proche de la masse)
    add_poly(root, [(34, 35.5), (57, 28.5), (57.6, 30.4), (34.6, 37.4)],
             '#262a33')
    add_poly(root, [(41, 41), (62, 34), (62.6, 36), (41.6, 43)], HAIR_SHADE)
    # pointes longues et fines (les mèches les plus basses du splash)
    for tri in [(36, 44), (40, 44), (37.5, 59)], [(52, 46), (56, 46), (55, 61)], \
               [(66, 42), (69, 43), (69, 58)]:
        outlined_poly(root, tri, HAIR_MAIN, outline_amt=1.1)
    # mèche latérale droite couvrant le haut de l'oreille
    lock = [(74, 34), (81, 40), (79, 62), (75, 54), (74, 44)]
    outlined_poly(root, lock, HAIR_MAIN, outline_amt=1.2)

    # --- ver maudit autour du cou (sous le menton, y ~87-100 ;
    # le canevas cheveux fait 89.1 de haut : le corps dépasse donc
    # légèrement, ce que le build accepte)
    body = [(22, 90.0), (32, 86.8), (44, 87.2), (54, 89.0), (60, 91.0),
            (60, 96.5), (52, 97.5), (42, 96.8), (31, 95.8), (22, 95.5)]
    outlined_poly(root, body, WORM_BODY, outline_amt=1.3)
    # reflets du dos
    add_poly(root, [(30, 88.8), (44, 88.7), (46, 90.1), (32, 90.2)], WORM_LIGHT)
    # anneaux de segmentation
    for quad in [(31.8, 87.1), (34.2, 87.0), (35.7, 95.7), (33.3, 95.9)], \
                [(39.8, 87.2), (42.2, 87.3), (43.7, 96.7), (41.3, 96.6)], \
                [(47.8, 88.1), (50.2, 88.5), (51.7, 97.3), (49.3, 97.0)]:
        add_poly(root, quad, WORM_DARK)
    # queue effilée à gauche
    tail = [(22, 89.5), (16.5, 92.5), (22, 95.8)]
    outlined_poly(root, tail, WORM_BODY, outline_amt=1.2)
    # tête à droite, reposant sur l'épaule
    head = ellipse_poly(63.5, 93.5, 7.2, 5.6, 18)
    outlined_poly(root, head, WORM_HEAD, outline_amt=1.2)
    for horn in [(60, 88.7), (61.6, 86.7), (62.7, 88.9)], \
                [(64.6, 88.3), (66.1, 86.6), (66.9, 88.7)]:
        add_poly(root, horn, '#6a4394')
    disc(root, 66.0, 91.9, 1.25, '#150a22')                     # œil
    add_poly(root, [(68.8, 94.8), (70.3, 95.7), (69.7, 96.7), (68.4, 95.9)],
             '#3a2260')                                          # bouche


def add_scar(root, anchor, mouth_w):
    """Cicatrice au coin de la bouche : entaille effilée partant du point
    le plus à droite du contour de la bouche, vers le bas-droite."""
    cx, cy = anchor
    length = max(2.4, min(5.2, 0.24 * mouth_w))
    thick = max(0.85, min(1.6, length * 0.30))
    # départ légèrement en retrait dans le coin, direction bas-droite
    sx, sy = cx - 0.9, cy - 0.2
    dx, dy = 0.80 * length, 0.60 * length
    px, py = -0.60, 0.80  # perpendiculaire unitaire
    quad = [(sx + px * thick / 2, sy + py * thick / 2),
            (sx + dx + px * thick * 0.12, sy + dy + py * thick * 0.12),
            (sx + dx - px * thick * 0.12, sy + dy - py * thick * 0.12),
            (sx - px * thick / 2, sy - py * thick / 2)]
    add_poly(root, quad, '#8a4f3d')


def add_studs(root, band_bbox):
    """Rangée de clous sur le brassard d'avant-bras."""
    x1, x2, y1, y2 = band_bbox
    w, h = x2 - x1, y2 - y1
    if w >= h:
        pts = [(x1 + w * f, (y1 + y2) / 2) for f in (0.3, 0.5, 0.7)]
    else:
        pts = [((x1 + x2) / 2, y1 + h * f) for f in (0.3, 0.5, 0.7)]
    for cx, cy in pts:
        disc(root, cx, cy, 2.2, '#000000')
        disc(root, cx, cy, 1.5, STUD)


def add_belt(root):
    """496 : bande de ceinture noire + nœud sur le pantalon blanc."""
    strip = [(2.5, 5.4), (13.3, 3.8), (24.2, 5.4), (24.2, 9.0),
             (13.3, 7.4), (2.5, 9.0)]
    outlined_poly(root, strip, '#17181d', outline_amt=0.9)
    knot = [(17.5, 8.2), (21.5, 8.2), (21.5, 12.2), (17.5, 12.2)]
    outlined_poly(root, knot, '#0c0d10', outline_amt=0.8)
    add_poly(root, [(18.2, 12.2), (19.6, 12.2), (19.2, 15.8), (18.4, 15.8)],
             '#17181d')
    add_poly(root, [(20.0, 12.2), (21.3, 12.2), (21.8, 15.2), (20.8, 15.6)],
             '#17181d')


def add_katana(root, cx0, guard_y, handle_end, pompom_c, bend, blade_w):
    """Katana redessiné (coordonnées canvas, pointe en haut)."""
    tip_y = 4.0
    n = 24
    left, right = [], []
    for k in range(n + 1):
        t = k / n  # 0 = garde, 1 = pointe
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        left.append((cx - hw, y))
        right.append((cx + hw, y))
    blade = left + right[::-1]
    # contour noir
    add_poly(root, expand_poly(blade, 1.2), '#000000')
    # lame
    steel = [(x, y + 1.2) for x, y in blade]
    add_poly(root, steel, '#ccd1d6')
    # dos de la lame (côté gauche, plus sombre) et tranchant (droit, clair)
    spine = []
    for k in range(n + 1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        spine.append((cx - hw + 1.2, y + 1.2))
    spine_r = []
    for k in range(n, -1, -1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        spine_r.append((cx - hw + 3.0, y + 1.2))
    add_poly(root, spine + spine_r, '#8f979e')
    edge = []
    for k in range(n + 1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        edge.append((cx + hw - 2.6, y + 1.2))
    edge_r = []
    for k in range(n, -1, -1):
        t = k / n
        cx = cx0 + bend * (t ** 1.6)
        y = guard_y - t * (guard_y - tip_y)
        hw = (blade_w / 2) * ((1 - t) ** 0.65) + 0.4
        edge_r.append((cx + hw - 1.1, y + 1.2))
    add_poly(root, edge + edge_r, '#f2f4f5')
    # garde (tsuba)
    add_poly(root, ellipse_poly(cx0, guard_y + 1.0, 9.4, 3.4, 18), '#000000')
    add_poly(root, ellipse_poly(cx0, guard_y + 1.0, 8.5, 2.6, 18), '#33241a')
    # manche sombre à croisillons
    hy0, hy1 = guard_y + 2.5, handle_end
    handle = [(cx0 - 4.4, hy0), (cx0 + 4.4, hy0),
              (cx0 + 3.8, hy1), (cx0 - 3.8, hy1)]
    add_poly(root, expand_poly(handle, 1.1), '#000000')
    add_poly(root, handle, '#2a1c16')
    span = (hy1 - hy0) / 4
    for i in range(4):
        ya = hy0 + span * i + 0.8
        yb = ya + span - 1.6
        add_poly(root, [(cx0 - 3.9, ya + 1.6), (cx0 + 3.9, ya),
                        (cx0 + 3.9, yb), (cx0 - 3.9, yb + 1.6)], '#4d3630')
    # embout + pompon blanc
    add_poly(root, [(cx0 - 3.8, hy1), (cx0 + 3.8, hy1),
                    (cx0 + 3.8, hy1 + 3.0), (cx0 - 3.8, hy1 + 3.0)], '#171310')
    px, py = pompom_c
    add_poly(root, star_poly(px, py, 9.6, 7.6, 12), '#000000')
    add_poly(root, star_poly(px, py, 8.2, 6.4, 12), '#f4f1e8')
    disc(root, px - 2.0, py + 2.2, 2.8, '#e3ddce')


SWORD_PARAMS = {
    1: dict(cx0=17.2, guard_y=85.0, handle_end=116.0, pompom_c=(17.2, 125.5),
            bend=5.0, blade_w=10.5),
    49: dict(cx0=17.7, guard_y=135.0, handle_end=166.0, pompom_c=(17.7, 176.0),
             bend=6.0, blade_w=11.0),
    96: dict(cx0=17.2, guard_y=132.0, handle_end=163.0, pompom_c=(17.2, 173.0),
             bend=6.0, blade_w=11.0),
}

ADAPTATION_LABEL = {
    'sword': 'katana redessiné (lame courbée, manche sombre, pompon blanc)',
    'hair': 'cheveux noirs en désordre (frange redessinée) + ver maudit (980)',
    'jaw': 'peau conservée, ombre chaude',
    'eye': "iris noirci (#12141a)",
    'mouth': 'inchangée + cicatrice au coin',
    'forearm': 'avant-bras nu + brassard sombre à clous',
    'torso': 't-shirt noir',
    'pants': 'pantalon blanc ample (+ ceinture sur 496)',
    'boots': 'pantalon blanc jusqu\'à la chaussure',
    'feet': 'chaussures noires',
    'gloves': 'brassard sombre cuir/métal',
    'bare_hands': 'peau conservée, manche noire',
    'other': 'copie conforme (grille FX)',
}


# ----------------------------------------------------------------------
# Construction d'une pièce
# ----------------------------------------------------------------------
def build_piece(cid):
    src = os.path.join(SRC, f'{cid}.svg')
    tree = ET.parse(src)
    root = tree.getroot()
    cat = CATEGORY[cid]
    palette = PALETTES[cat]
    width = float(re.search(r"[-0-9.]+", root.attrib.get('width', '0')).group(0))
    height = float(re.search(r"[-0-9.]+", root.attrib.get('height', '0')).group(0))

    parent = {c: p for p in root.iter() for c in p}
    paths = [el for el in root.iter(f'{{{NS}}}path')]

    # besoins géométriques AVANT recoloration (coordonnées canvas)
    mouth_bbox = None
    band_bbox = None
    scar_anchor = None
    scar_w = 0.0
    if cat in ('mouth', 'forearm'):
        subs_all = [path_canvas_points(el, parent) for el in paths]
        if cat == 'mouth':
            # ancrage : point le plus à droite du contour noir de la bouche
            black_subs = [s for el, s in zip(paths, subs_all)
                          if el.attrib.get('fill', '').strip().lower() == '#000000']
            use = black_subs or subs_all
            bb = all_points_bbox(use)
            if bb:
                pts = [p for subs in use for sub in subs for p in sub]
                maxx = max(p[0] for p in pts)
                ys = [p[1] for p in pts if p[0] >= maxx - 0.6]
                scar_anchor = (maxx, sum(ys) / len(ys))
                scar_w = bb[1] - bb[0]
            mouth_bbox = bb
        else:
            band_subs = [path_canvas_points(el, parent) for el, s in zip(paths, subs_all)
                         if el.attrib.get('fill', '').strip().lower() in ('#151f40', '#3d4772')]
            if band_subs:
                band_bbox = all_points_bbox(band_subs)

    if cat == 'sword':
        # on remplace tout le dessin par le katana
        for el in paths:
            parent[el].remove(el)
        add_katana(root, **SWORD_PARAMS[cid])
    else:
        # recoloration des remplissages et des stops de dégradés
        for el in root.iter():
            if el.tag.endswith('}stop'):
                sc = el.attrib.get('stop-color')
                if sc:
                    el.attrib['stop-color'] = remap_color(sc, palette, cid)
        for el in paths:
            fill = el.attrib.get('fill')
            if fill and not fill.strip().startswith('url('):
                el.attrib['fill'] = remap_color(fill, palette, cid)
        # ajouts géométriques (racine, coordonnées canvas)
        if cid == 980:
            add_fringe_and_worm(root)
        elif cat == 'mouth' and scar_anchor:
            add_scar(root, scar_anchor, scar_w)
        elif cat == 'forearm' and band_bbox:
            add_studs(root, band_bbox)
        elif cid == 496:
            add_belt(root)

    out = os.path.join(DST, f'{cid}.svg')
    tree.write(out, encoding='UTF-8', xml_declaration=True)
    return width, height


def main():
    os.makedirs(DST, exist_ok=True)
    src_files = sorted(int(f[:-4]) for f in os.listdir(SRC)
                       if f.endswith('.svg') and f[:-4].isdigit())
    missing = [c for c in src_files if c not in CATEGORY]
    extra = [c for c in CATEGORY if c not in src_files]
    if missing or extra:
        print(f"ERREUR mapping : non catégorisés={missing} absents={extra}",
              file=sys.stderr)
        return 1
    if os.path.isdir(DST):
        for f in os.listdir(DST):
            if f.endswith('.svg'):
                os.remove(os.path.join(DST, f))
    rows = []
    for cid in src_files:
        if cid == 2546:
            shutil.copyfile(os.path.join(SRC, f'{cid}.svg'),
                            os.path.join(DST, f'{cid}.svg'))
            w = h = None
            txt = open(os.path.join(SRC, f'{cid}.svg'), encoding='utf-8').read()
            m1 = re.search(r'width="([\d.]+)px"', txt)
            m2 = re.search(r'height="([\d.]+)px"', txt)
            w = float(m1.group(1)) if m1 else 0
            h = float(m2.group(1)) if m2 else 0
        else:
            w, h = build_piece(cid)
        rows.append([f'{cid}.svg', CATEGORY[cid], PARTIE.get(cid, ''),
                     f'{w:g}', f'{h:g}', ADAPTATION_LABEL[CATEGORY[cid]]])
        print(f"{cid}.svg [{CATEGORY[cid]}] OK")
    with open(os.path.join(DST, 'mapping.csv'), 'w', newline='', encoding='utf-8') as f:
        wr = csv.writer(f)
        wr.writerow(['fichier (TechnoNinja)', 'catégorie', 'partie',
                     'width', 'height', 'adaptation'])
        wr.writerows(rows)
    if UNMAPPED:
        seen = {}
        for cid, col in UNMAPPED:
            seen.setdefault(col, []).append(cid)
        print("\nCouleurs non prévues (fallback désaturé) :")
        for col, cids in sorted(seen.items()):
            print(f"  {col} : pièces {sorted(set(cids))}")
    print(f"\n{len(rows)} pièces écrites dans {DST}/")
    return 0


if __name__ == '__main__':
    sys.exit(main())
