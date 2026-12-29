#!/usr/bin/env python3
"""
TojiVal v4 — TRANSPLANT AU NIVEAU FLUX SWF (stream-clone).

Les v3.0-v3.3 passaient par les SVG exportés FFDec puis ré-encodés par
notre builder : le jeu rendait des zones transparentes (frange, gants,
torse) puis, selon les correctifs testés, des régressions. Diagnostic
par décodage des shapes sources du mod Jujutsu Kaisen.bmod (qui
fonctionnent en jeu) : contours d'orientations MIXTES, un seul côté
de remplissage par contour, ordre de flux précis (aplats d'abord,
anneau noir en dernier), grouping en runs.

La v4 contourne les SVG : elle décode les shapes sources du .bmod
(tools/export_swf_shapes_svg.decode_shape), transforme les contours
(mêmes modes bbox que la v3), aplatit les dégradés en solides, et
ré-encode un flux d'arêtes structurellement identique (mêmes côtés
de fill par contour, même ordre), avec les couleurs translantées
ajoutées EN FIN de tableau de fills (les index d'origine restent
valides ; le jeu recolore certains index par index — vu sur les
gants : peau rendue bleu roi).

Les gants (a_WeaponFists*, sans équivalent Hanbok) sont clonés depuis
la shape de base correspondante (structure saine en jeu) avec les
couleurs remappées peau/ombre/sangle.

Build :
    python3 tools/build_toji_v4.py
    -> écrit directement Gfx_TechnoNinja_Toji.swf
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import build_toji_val as B
import build_toji_v3 as V3

JJK = 'Jujutsu Kaisen.bmod'
BASE = 'Gfx_TechnoNinja.swf'
OUT = 'Gfx_TechnoNinja_Toji.swf'

PANTS_MAP = {(0xcd, 0xcd, 0xcf): (0xef, 0xee, 0xea),
             (0xa2, 0xa1, 0xaf): (0xd5, 0xd2, 0xc9),
             (0xae, 0xae, 0xae): (0xef, 0xee, 0xea)}
DARK_MAP = {(0xa2, 0xa1, 0xaf): (0x1d, 0x1f, 0x26),
            (0x3d, 0x44, 0x5a): (0x11, 0x13, 0x18),
            (0xcd, 0xcd, 0xcf): (0x23, 0x25, 0x2c)}
JAW_MAP = {(0xa2, 0x79, 0x74): (0xee, 0xd0, 0xb8)}


# ----------------------------------------------------------------------
def decode(pth, cid):
    f = R.parse_swf(pth)
    tag = f['shapes'][cid]['tag']
    _c, bounds, fills, _lines, runs = E.decode_shape(f['body'], tag['pos'], tag['type'])
    return tag, bounds, fills, runs


def resolve(fill):
    """Fill décodé -> (r,g,b) ou None. Dégradés aplatis au stop médian."""
    if fill is None:
        return None
    if fill[0] == 'solid':
        return fill[1][:3]
    if fill[0] in ('linear', 'radial'):
        stops = fill[3]
        return stops[len(stops) // 2][1][:3]
    return (255, 0, 255)


def contour_pts(contour):
    pts = []
    for seg in contour:
        if seg[0] == 'M':
            pts.append(seg[1])
        elif seg[0] == 'L':
            pts.append(seg[2])
        else:
            pts.append(seg[3])
    return pts


def sampled_pts(contour):
    """Points + échantillons des courbes quadratiques (les extrema
    des Q dépassent souvent les endpoints : la bbox source doit les
    inclure, comme les bbox cibles côté SVG)."""
    pts = []
    for seg in contour:
        if seg[0] == 'M':
            pts.append(seg[1])
        elif seg[0] == 'L':
            pts.append(seg[1])
            pts.append(seg[2])
        else:
            (x0, y0), (cx, cy), (x1, y1) = seg[1], seg[2], seg[3]
            pts.append(seg[1])
            for tt in (0.25, 0.5, 0.75):
                pts.append(((1 - tt) ** 2 * x0 + 2 * (1 - tt) * tt * cx + tt * tt * x1,
                            (1 - tt) ** 2 * y0 + 2 * (1 - tt) * tt * cy + tt * tt * y1))
            pts.append(seg[3])
    return pts


def xform_pt(p, fn):
    return fn(p[0], p[1])


def _signed_area_pts(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return a / 2


def reverse_contour(contour):
    """Inverse le sens d'un contour fermé (même région, winding
    opposé) en préservant les courbes quadratiques."""
    segs = []
    cur = contour[0][1] if contour else None
    for seg in contour:
        if seg[0] == 'M':
            cur = seg[1]
        elif seg[0] == 'L':
            segs.append(('L', cur, seg[2]))
            cur = seg[2]
        else:
            segs.append(('Q', cur, seg[2], seg[3]))
            cur = seg[3]
    if not segs:
        return contour
    out = [('M', segs[-1][-1])]
    for s in reversed(segs):
        if s[0] == 'L':
            out.append(('L', s[2], s[1]))
        else:
            out.append(('Q', s[3], s[2], s[1]))
    return out


def xform_seg(seg, fn):
    if seg[0] == 'M':
        return ('M', fn(seg[1]))
    if seg[0] == 'L':
        return ('L', fn(seg[1]), fn(seg[2]))
    return ('Q', fn(seg[1]), fn(seg[2]), fn(seg[3]))


class FillPool:
    """Index 1-based ; amorcé avec les fills d'origine (index préservés),
    nouvelles couleurs ajoutées en fin."""

    def __init__(self, initial):
        self.rgbs = list(initial)

    def idx(self, rgb):
        for i, c in enumerate(self.rgbs):
            if c == rgb:
                return i + 1
        self.rgbs.append(rgb)
        return len(self.rgbs)


# ----------------------------------------------------------------------
# Filtres contours (coordonnées brutes du shape source)
# ----------------------------------------------------------------------
def _cy_frac(contour, ymin_px, h_px):
    pts = contour_pts(contour)
    bb = B.bbox_of(pts)
    return ((bb[2] + bb[3]) / 2 - ymin_px) / h_px, bb


def eyes_filter(contour, ymin_px, h_px):
    cyf, bb = _cy_frac(contour, ymin_px, h_px)
    return cyf < 0.52 and (bb[3] - ymin_px) / h_px < 0.55


def mouth_filter(contour, fill_rgb, ymin_px, h_px):
    cyf, bb = _cy_frac(contour, ymin_px, h_px)
    if cyf < 0.70:
        return False
    if fill_rgb == (0xa2, 0x79, 0x74) and (bb[3] - bb[2]) < 3.0 and cyf > 0.90:
        return False
    return True


# ----------------------------------------------------------------------
# Transplantation d'un shape source (flux SWF) -> runs transformés
# ----------------------------------------------------------------------
def transplant_runs(src_path, src_cid, dst_bbox, target_bounds_twips,
                    mode='fill', v_anchor='top', contour_filter=None,
                    recolor=None, pad=False, flip_small_positive=False,
                    dy=0.0):
    _tag, bounds, fills, runs = decode(src_path, src_cid)
    ymin_px = bounds[2] / R.TW
    h_px = (bounds[3] - bounds[2]) / R.TW
    items = []  # (rgb_f0, rgb_f1, contour)
    for f0, f1, _ln, contours in runs:
        r0, r1 = resolve(f0), resolve(f1)
        if recolor:
            if r0 in recolor:
                r0 = recolor[r0]
            if r1 in recolor:
                r1 = recolor[r1]
        for c in contours:
            if len(c) < 2:
                continue
            if contour_filter is not None and not contour_filter(c, r0, r1):
                continue
            items.append((r0, r1, c))
    if not items:
        raise RuntimeError(f'transplant {src_cid}: aucun contour gardé')
    pts = [p for _a, _b, c in items for p in sampled_pts(c)]
    sbb = B.bbox_of(pts)
    if flip_small_positive:
        # Dents transparentes (captures 15-19) : les petites mèches
        # détail ont un winding opposé à la masse principale et
        # s'annulent mutuellement dans le remplissage du moteur.
        # On inverse leur sens (même région peinte, winding aligné).
        # L'anneau de contour (grand positif) n'est pas touché.
        total_area = max(1e-9, (sbb[1] - sbb[0]) * (sbb[3] - sbb[2]))
        flipped = []
        for r0, r1, c in items:
            cpts = sampled_pts(c)
            if len(cpts) >= 3 and _signed_area_pts(cpts) > 0:
                cb = B.bbox_of(cpts)
                if (cb[1] - cb[0]) * (cb[3] - cb[2]) < 0.25 * total_area:
                    c = reverse_contour(c)
            flipped.append((r0, r1, c))
        items = flipped
    sw = max(1e-6, sbb[1] - sbb[0])
    sh = max(1e-6, sbb[3] - sbb[2])
    tw = dst_bbox[1] - dst_bbox[0]
    th = dst_bbox[3] - dst_bbox[2]
    if mode == 'fill':
        sx, sy = tw / sw, th / sh
        tx, ty = dst_bbox[0] - sbb[0] * sx, dst_bbox[2] - sbb[2] * sy
    elif mode == 'uniform-w':
        sx = sy = tw / sw
        tx = dst_bbox[0] - sbb[0] * sx
        if v_anchor == 'top':
            ty = dst_bbox[2] - sbb[2] * sy
        elif v_anchor == 'bottom':
            ty = dst_bbox[3] - sbb[3] * sy
        else:
            ty = (dst_bbox[2] + dst_bbox[3]) / 2 - (sbb[2] + sbb[3]) / 2 * sy
    elif mode == 'fit':
        sx = sy = min(tw / sw, th / sh)
        ty = dst_bbox[3] - sbb[3] * sy
        tx = (dst_bbox[0] + dst_bbox[1]) / 2 - (sbb[0] + sbb[1]) / 2 * sx
    else:
        raise ValueError(mode)
    # canvas cible -> coordonnées Flash locales : + bounds_min cible
    bx = target_bounds_twips[0] / R.TW
    by = target_bounds_twips[2] / R.TW

    def fn(x, y):
        return (x * sx + tx + bx, y * sy + ty + by + dy)

    seed = [resolve(f) for f in fills]
    if pad:
        # Le moteur recolore par index certains slots des armes
        # (gants bleus en jeu) : on pousse les vraies couleurs au-delà
        # de la zone recolorée avec des fills factices non référencés.
        pool = FillPool([(0, 0, 0)] + [(1, 1, 1)] * 22
                        + [c for c in seed if c is not None])
    else:
        pool = FillPool([c for c in seed if c is not None])
    out_runs = []
    for r0, r1, c in items:
        i0 = pool.idx(r0) if r0 else None
        i1 = pool.idx(r1) if r1 else None
        nc = [xform_seg(s, lambda p: fn(p[0], p[1])) for s in c]
        out_runs.append((i0, i1, nc))
    return pool.rgbs, out_runs


def glove_color(rgb):
    if rgb is None:
        return None
    if rgb == (0, 0, 0):
        return (0, 0, 0)
    r, g, b = rgb
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
    # Cyan vif uniquement (forte saturation) : les gris-bleutés
    # métalliques du gant de base ((104,126,130)...) doivent rester
    # des ombres peau, pas devenir la sangle sombre.
    if b > 90 and b - r > 60 and (max(rgb) - min(rgb)) > 70:
        return (38, 40, 47)      # accents cyan -> sangle sombre
    if lum > 0.72:
        return (238, 208, 184)   # peau claire
    if lum > 0.38:
        return (162, 121, 116)   # ombre peau
    return (35, 36, 43)


def glove_runs(cid):
    """Clone structurel du gant de base, couleurs remappées ; contours
    gardent leurs index de fills d'origine quand la couleur remappée
    existe déjà dans le tableau, sinon ajout en fin (évite les slots
    recolorés par le jeu)."""
    _tag, _bounds, fills, runs = decode(BASE, cid)
    pool = FillPool([resolve(f) for f in fills])
    out = []
    for f0, f1, _ln, contours in runs:
        r0, r1 = resolve(f0), resolve(f1)
        m0, m1 = glove_color(r0), glove_color(r1)
        i0 = pool.idx(m0) if m0 else None
        i1 = pool.idx(m1) if m1 else None
        for c in contours:
            if len(c) >= 2:
                out.append((i0, i1, list(c)))
    return pool.rgbs, out


# ----------------------------------------------------------------------
# Encodage d'un flux de contours (structure calquée sur la source)
# ----------------------------------------------------------------------
def build_shape_stream(cid, orig_bounds_twips, shape_num, rgbs, runs):
    """Encodage fidèle au flux source : StyleChange par contour avec
    suivi d'état (les fills persistent entre records — un contour
    sans fill0 hérite de l'état courant SAUF si un NewStyles reset
    l'état à (0,0), comme dans les shapes d'origine). Ordre des flags
    sur le fil : newStyles, lineStyle, fillStyle1, fillStyle0,
    moveTo ; index lus dans l'ordre fill0 puis fill1 (identique au
    flux source décodé par l'exporter)."""
    use_alpha = shape_num >= 3
    fills = [('solid', (r, g, b, 255)) for r, g, b in rgbs]
    norm = []
    for i0, i1, c in runs:
        if not c:
            continue
        if c[0][0] != 'M':
            c = [('M', c[0][1])] + list(c)
        norm.append((i0, i1, [c]))
    runs = norm
    xs = [orig_bounds_twips[0], orig_bounds_twips[1]]
    ys = [orig_bounds_twips[2], orig_bounds_twips[3]]
    for _i0, _i1, contours in runs:
        for c in contours:
            for seg in c:
                for p in seg[1:]:
                    xs.append(int(round(p[0] * R.TW)))
                    ys.append(int(round(p[1] * R.TW)))
    bounds = (min(xs), max(xs), min(ys), max(ys))
    content = bytearray(struct.pack('<H', cid))
    bw = R.BitWriter()
    R.encode_rect(bw, *bounds)
    content += bw.to_bytes()
    fill_bytes = R.encode_fill_array(fills, use_alpha)
    content += fill_bytes
    content.append(0)
    maxidx = 1
    for i0, i1, _c in runs:
        maxidx = max(maxidx, i0 or 0, i1 or 0)
    nfb = max(1, maxidx.bit_length())
    bw = R.BitWriter()
    bw.write(nfb, 4)
    bw.write(0, 4)
    state0 = state1 = 0

    def flush_bits():
        content.extend(bw.to_bytes())
        bw.bytes.clear()

    for f0idx, f1idx, contours in runs:
        t0, t1 = f0idx or 0, f1idx or 0
        for segs in contours:
            need_reset = (t0 == 0 and state0 != 0) or (t1 == 0 and state1 != 0)
            set0 = (t0 != 0 and (t0 != state0 or need_reset))
            set1 = (t1 != 0 and (t1 != state1 or need_reset))
            first = segs[0][1]
            mx, my = int(round(first[0] * R.TW)), int(round(first[1] * R.TW))
            mb = max(R.signed_bits_needed(mx), R.signed_bits_needed(my), 1)
            bw.write(0, 1)  # typeFlag
            bw.write(1 if need_reset else 0, 1)  # newStyles
            bw.write(0, 1)  # lineStyle
            bw.write(1 if set1 else 0, 1)  # fillStyle1 (ordre du fil)
            bw.write(1 if set0 else 0, 1)  # fillStyle0
            bw.write(1, 1)  # moveTo
            bw.write(mb, 5)
            bw.write_signed(mx, mb)
            bw.write_signed(my, mb)
            if set0:
                bw.write(t0, nfb)
            if set1:
                bw.write(t1, nfb)
            if need_reset:
                flush_bits()
                content += fill_bytes
                content.append(0)
                bw.write(nfb, 4)
                bw.write(0, 4)
            state0, state1 = t0, t1
            cur = (mx, my)
            for seg in segs[1:]:
                if seg[0] == 'L':
                    ex, ey = int(round(seg[2][0] * R.TW)), int(round(seg[2][1] * R.TW))
                    dx, dy = ex - cur[0], ey - cur[1]
                    if dx == 0 and dy == 0:
                        continue
                    nb = max(R.signed_bits_needed(dx), R.signed_bits_needed(dy), 2)
                    bw.write(1, 1)
                    bw.write(1, 1)
                    bw.write(nb - 2, 4)
                    bw.write(1, 1)
                    bw.write_signed(dx, nb)
                    bw.write_signed(dy, nb)
                    cur = (ex, ey)
                elif seg[0] == 'Q':
                    cx, cy = int(round(seg[2][0] * R.TW)), int(round(seg[2][1] * R.TW))
                    ex, ey = int(round(seg[3][0] * R.TW)), int(round(seg[3][1] * R.TW))
                    vals = (cx - cur[0], cy - cur[1], ex - cx, ey - cy)
                    if vals == (0, 0, 0, 0):
                        continue
                    nb = max([R.signed_bits_needed(v) for v in vals] + [2])
                    bw.write(1, 1)
                    bw.write(0, 1)
                    bw.write(nb - 2, 4)
                    for v in vals:
                        bw.write_signed(v, nb)
                    cur = (ex, ey)
    bw.write(0, 6)
    content += bw.to_bytes()
    return bytes(content)


# ----------------------------------------------------------------------
# Table de correspondance (même que v3)
# ----------------------------------------------------------------------
_SIMPLE = [
    (149, 214, 'fill', {'recolor': JAW_MAP}),
    # Cheveux baissés de +5 (capture 23 : frange trop haute sur le
    # crâne ; pointes à -35.9, sourcils à -29.7 -> écart visé ~1.2).
    # Avant et arrière ensemble pour garder l'alignement latéral.
    (980, 264, 'uniform-w', {'v_anchor': 'top', 'inset': 0.05, 'flip': True, 'dy': 5.0}),
    (948, 262, 'uniform-w', {'v_anchor': 'top', 'dy': 5.0}),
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
_MOUTHS_EXTRACT = [(931, 290), (867, 280), (885, 282)]
_SWORDS = [1, 49, 96]


def target_bbox(cid, mode='all'):
    _W, _H, paths = B.load_base(cid)
    if mode == 'nonskin':
        bb = V3.target_bbox(cid, 'nonskin')
    else:
        bb = V3.target_bbox(cid, 'all')
    return bb


def inset_bbox(bb, f):
    cx, cy = (bb[0] + bb[1]) / 2, (bb[2] + bb[3]) / 2
    w = (bb[1] - bb[0]) * (1 - 2 * f)
    h = (bb[3] - bb[2]) * (1 - 2 * f)
    return (cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2)


def main():
    base = R.parse_swf(BASE)
    shapes = base['shapes']
    simple = {v: (s, m, o) for v, s, m, o in _SIMPLE}
    eyes = dict(_EYES)
    mouths_src = dict(_MOUTHS_SRC)
    mouths_ext = dict(_MOUTHS_EXTRACT)
    new_contents = {}
    for cid in sorted(shapes):
        if cid not in (list(simple) + list(eyes) + list(mouths_src) +
                       list(mouths_ext) + _SWORDS + V3.B.GLOVE_CIDS if hasattr(V3, 'B') else []):
            pass
        shape = shapes[cid]
        tb = shape['bounds']
        snum = shape['shape_num']
        if cid in simple:
            src, mode, opts = simple[cid]
            bb = target_bbox(cid, 'all')
            if opts.get('inset'):
                bb = inset_bbox(bb, opts['inset'])
            rgbs, runs = transplant_runs(
                JJK, src, bb, tb, mode=mode,
                v_anchor=opts.get('v_anchor', 'top'),
                recolor=opts.get('recolor'),
                flip_small_positive=opts.get('flip', False),
                dy=opts.get('dy', 0.0))
            if opts.get('brassard'):
                # sangle sombre : contours bonus depuis les contours
                # transplantés (bande découpée sur la silhouette)
                rgbs, runs = add_brassard(runs, rgbs)
        elif cid in eyes:
            src = eyes[cid]
            _t, bounds, _f, _r = decode(JJK, src)
            ymin_px = bounds[2] / R.TW
            h_px = (bounds[3] - bounds[2]) / R.TW
            rgbs, runs = transplant_runs(
                JJK, src, target_bbox(cid, 'nonskin'), tb, mode='uniform-w',
                v_anchor='center',
                contour_filter=lambda c, r0, r1: eyes_filter(c, ymin_px, h_px))
        elif cid in mouths_src:
            rgbs, runs = transplant_runs(JJK, mouths_src[cid],
                                         target_bbox(cid, 'all'), tb, mode='fill')
        elif cid in mouths_ext:
            src = mouths_ext[cid]
            _t, bounds, _f, _r = decode(JJK, src)
            ymin_px = bounds[2] / R.TW
            h_px = (bounds[3] - bounds[2]) / R.TW

            def mf(c, r0, r1, _y=ymin_px, _h=h_px):
                return mouth_filter(c, r0 or r1, _y, _h)

            rgbs, runs = transplant_runs(
                JJK, src, target_bbox(cid, 'all'), tb, mode='uniform-w',
                v_anchor='bottom', contour_filter=mf)
        elif cid in _SWORDS:
            rgbs, runs = transplant_runs(JJK, 212, target_bbox(cid, 'all'), tb,
                                         mode='fit')
        elif cid in B.GLOVE_CIDS or cid in (1222, 1530, 1532, 1534,
                                             2042, 2046, 2074, 2078):
            # Variantes gant oubliees par la liste historique :
            # le moteur place des shapes en dehors de GLOVE_CIDS
            # (gant gauche bleu roi en jeu = palette stock dont les
            # gris sentinel sont recolorés par le schéma joueur).
            rgbs, runs = glove_runs(cid)
        else:
            continue
        new_contents[cid] = build_shape_stream(cid, tb, snum, rgbs, runs)
        print(f'{cid}.svg OK ({len(runs)} contours)')
    # assemblage SWF (même logique que replace_shapes_in_swf.main)
    def encode_tag(tag_type, content):
        if len(content) < 63:
            return struct.pack('<H', (tag_type << 6) | len(content)) + content
        return (struct.pack('<H', (tag_type << 6) | 0x3F)
                + struct.pack('<I', len(content)) + content)

    out = bytearray(base['body'][:base['header_len']])
    for tag in base['tags']:
        new_content = None
        if tag['type'] in (2, 22, 32):
            br = R.BitReader(base['body'], tag['pos'])
            if br.u16() in new_contents:
                cid = R.BitReader(base['body'], tag['pos']).u16()
                new_content = new_contents[cid]
        out += encode_tag(tag['type'], new_content) if new_content is not None else tag['raw']
    header = b'CWS' + bytes([base['ver']]) + struct.pack('<I', 8 + len(out))
    with open(OUT, 'wb') as fh:
        fh.write(header)
        fh.write(__import__('zlib').compress(bytes(out), 9))
    print(f'Écrit : {OUT} ({os.path.getsize(OUT)} octets, '
          f'{len(new_contents)} shapes remplacées)')
    # vérification : relecture + décodage de chaque shape remplacée
    check = R.parse_swf(OUT)
    n = 0
    for cid in new_contents:
        tag = check['shapes'][cid]['tag']
        E.decode_shape(check['body'], tag['pos'], tag['type'])
        n += 1
    print(f'Verification : {n} shapes relues et décodées OK')
    return 0


def add_brassard(runs, rgbs):
    """Ajoute une sangle sombre sur les avant-bras transplantés.
    runs: liste (i0,i1,contour). Retourne (rgbs, runs) mis à jour via
    un conteneur simple — implémentation volontairement minimale :
    on ajoute des contours rectangulaires sombres découpés à la bbox."""
    pool = FillPool(rgbs)
    dark = pool.idx((35, 36, 43))  # #23242b
    pts = [p for _a, _b, c in runs for p in contour_pts(c)]
    bb = B.bbox_of(pts)
    x0, x1, y0, y1 = bb
    axis_x = (x1 - x0) >= (y1 - y0)
    span = (x1 - x0) if axis_x else (y1 - y0)
    a = 0.52 * span
    b = 0.70 * span
    # rectangle de sangle (sera rogné grossièrement par la silhouette
    # via le peintre : on le limite à la bbox, il débordera léger)
    if axis_x:
        rect = [('M', (x0 + a, y0)), ('L', (x0 + a, y0), (x0 + b, y0)),
                ('L', (x0 + b, y0), (x0 + b, y1)), ('L', (x0 + b, y1), (x0 + a, y1)),
                ('L', (x0 + a, y1), (x0 + a, y0))]
    else:
        rect = [('M', (x0, y0 + a)), ('L', (x0, y0 + a), (x1, y0 + a)),
                ('L', (x1, y0 + a), (x1, y0 + b)), ('L', (x1, y0 + b), (x0, y0 + b)),
                ('L', (x0, y0 + b), (x0, y0 + a))]
    runs.append((None, dark, rect))
    if rgbs and pool.rgbs is rgbs:
        pass
    return pool.rgbs, runs


if __name__ == '__main__':
    sys.exit(main())
