#!/usr/bin/env python3
"""
Remplace les shapes d'un SWF par les SVG du mod Trunks, sans FFDec/Java.

Principe (inverse de l'export FFDec) :
  * chaque fichier ``<id>.svg`` du dossier shapes remplace le
    DefineShape/2/3 du même characterId dans le SWF ;
  * le pivot de la shape d'origine (ses bounds) est conservé, donc
    l'alignement dans les animations est inchangé ;
  * les dégradés linéaires SVG (convention FFDec : x1=-819.2,
    x2=819.2, gradientTransform) sont reconvertis en matrices de
    dégradé SWF ; les contours sont encodés en edges L/Q SWF ;
  * les tags non remplacés sont recopiés octet par octet.

Usage :
    python3 tools/replace_shapes_in_swf.py <skin.swf> <dossier_svg> <sortie.swf>

    python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TrunksVal Gfx_TrunksVal.swf

Les fichiers SVG sans shape correspondante dans le SWF (ex. 2513,
2514, 2546, 2547 pour Gfx_TechnoNinja.swf) sont signalés et ignorés.
Bibliothèque standard uniquement.
"""

import math
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
import zlib

SVG_NS = "{http://www.w3.org/2000/svg}"
TW = 20  # twips par pixel
GRAD_K = 819.2  # convention FFDec : gradient SWF -1..1 -> x1=-819.2, x2=819.2


# ----------------------------------------------------------------------
# Lecture SWF (tags + bornes des shapes)
# ----------------------------------------------------------------------

class BitReader:
    def __init__(self, data, pos=0):
        self.d = data
        self.pos = pos
        self.bit = 0

    def read(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.d[self.pos] >> (7 - self.bit)) & 1)
            self.bit += 1
            if self.bit == 8:
                self.bit = 0
                self.pos += 1
        return v

    def sread(self, n):
        if n == 0:
            return 0
        v = self.read(n)
        return v - (1 << n) if v >= (1 << (n - 1)) else v

    def align(self):
        if self.bit:
            self.bit = 0
            self.pos += 1

    def u8(self):
        self.align()
        v = self.d[self.pos]
        self.pos += 1
        return v

    def u16(self):
        self.align()
        v, = struct.unpack_from("<H", self.d, self.pos)
        self.pos += 2
        return v

    def bytes(self, n):
        self.align()
        v = self.d[self.pos:self.pos + n]
        self.pos += n
        return v


def read_rect(br):
    nb = br.read(5)
    vals = [br.sread(nb) for _ in range(4)]
    br.align()
    return vals  # x1, x2, y1, y2 (twips)


def read_matrix(br):
    has_scale = br.read(1)
    scale_x = scale_y = None
    if has_scale:
        n = br.read(5)
        scale_x = br.sread(n) / 65536.0 if n else 0.0
        scale_y = br.sread(n) / 65536.0 if n else 0.0
    has_rot = br.read(1)
    rot0 = rot1 = None
    if has_rot:
        n = br.read(5)
        rot0 = br.sread(n) / 65536.0 if n else 0.0
        rot1 = br.sread(n) / 65536.0 if n else 0.0
    nb = br.read(5)
    tx = br.sread(nb) if nb else 0
    ty = br.sread(nb) if nb else 0
    br.align()
    return (scale_x, scale_y, rot0, rot1, tx, ty)


def parse_swf(path):
    data = open(path, "rb").read()
    sig, ver = data[:3], data[3]
    if sig == b"CWS":
        body = zlib.decompress(data[8:])
    elif sig == b"FWS":
        body = data[8:]
    else:
        raise ValueError(f"signature SWF non supportée : {sig!r} (ZWS/LZMA non géré)")
    br = BitReader(body)
    rect = read_rect(br)
    br.pos += 4  # frame rate + frame count
    header_len = br.pos
    tags = []
    while br.pos < len(body):
        off = br.pos
        header, = struct.unpack_from("<H", body, br.pos)
        br.pos += 2
        ttype, tlen = header >> 6, header & 0x3F
        if tlen == 0x3F:
            tlen, = struct.unpack_from("<I", body, br.pos)
            br.pos += 4
        tags.append(dict(type=ttype, pos=br.pos, len=tlen, off=off,
                         raw=body[off:br.pos + tlen]))
        br.pos += tlen
        if ttype == 0:
            break
    shapes = {}
    for tag in tags:
        if tag["type"] in (2, 22, 32, 83):
            br2 = BitReader(body, tag["pos"])
            cid = br2.u16()
            bounds = read_rect(br2)
            shapes[cid] = dict(tag=tag, bounds=bounds,
                               shape_num={2: 1, 22: 2, 32: 3, 83: 4}[tag["type"]])
    return dict(sig=sig, ver=ver, body=body, header_len=header_len,
                tags=tags, shapes=shapes, rect=rect)


# ----------------------------------------------------------------------
# Affines 2x3 : (a,b,c,d,e,f)  x' = a*x + c*y + e ; y' = b*x + d*y + f
# ----------------------------------------------------------------------

IDENT = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def compose(m2, m1):
    """Applique m1 puis m2."""
    a2, b2, c2, d2, e2, f2 = m2
    a1, b1, c1, d1, e1, f1 = m1
    return (a2 * a1 + c2 * b1, b2 * a1 + d2 * b1,
            a2 * c1 + c2 * d1, b2 * c1 + d2 * d1,
            a2 * e1 + c2 * f1 + e2, b2 * e1 + d2 * f1 + f2)


def invert(m):
    a, b, c, d, e, f = m
    det = a * d - b * c
    if abs(det) < 1e-18:
        raise ValueError("matrice singulière")
    return (d / det, -b / det, -c / det, a / det,
            (c * f - d * e) / det, (b * e - a * f) / det)


def apply_affine(m, x, y):
    a, b, c, d, e, f = m
    return (a * x + c * y + e, b * x + d * y + f)


def parse_transform(text):
    m = re.search(r"matrix\(([^)]+)\)", text or "")
    if not m:
        raise ValueError(f"transform non supporté : {text!r} (matrix(...) requis)")
    vals = [float(v) for v in re.findall(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", m.group(1))]
    if len(vals) != 6:
        raise ValueError(f"matrix invalide : {text!r}")
    return tuple(vals)


# ----------------------------------------------------------------------
# Parsing SVG du mod
# ----------------------------------------------------------------------

TOKEN_RE = re.compile(r"[MLQZHVmlqzhv]|-?\d+\.?\d*(?:e[+-]?\d+)?")


def parse_path_d(d):
    """Retourne une liste de contours ; chaque contour est une liste de
    segments ('L', p0, p1) / ('Q', p0, ctrl, p1) en coordonnées locales."""
    tokens = TOKEN_RE.findall(d)
    contours = []
    cur_contour = None
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    cmd = None
    i = 0

    def num():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def add_seg(seg):
        nonlocal cur_contour
        if cur_contour is None:
            cur_contour = []
            contours.append(cur_contour)
        cur_contour.append(seg)

    while i < len(tokens):
        if re.match(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                if cur_contour and cur != start:
                    add_seg(("L", cur, start))
                cur = start
                cur_contour = None
                continue
        if cmd in ("M", "m"):
            x, y = num(), num()
            if cmd == "m":
                x += cur[0]
                y += cur[1]
            cur = start = (x, y)
            cur_contour = [(x, y)]  # marqueur de départ, remplacé ci-dessous
            contours.append(cur_contour)
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "H", "V", "l", "h", "v"):
            if cmd in ("L", "l"):
                x, y = num(), num()
                if cmd == "l":
                    x += cur[0]
                    y += cur[1]
                nxt = (x, y)
            elif cmd in ("H", "h"):
                x = num()
                nxt = (x + (cur[0] if cmd == "h" else 0.0), cur[1])
            else:
                y = num()
                nxt = (cur[0], y + (cur[1] if cmd == "v" else 0.0))
            add_seg(("L", cur, nxt))
            cur = nxt
        elif cmd in ("Q", "q"):
            cx, cy, x, y = num(), num(), num(), num()
            if cmd == "q":
                cx += cur[0]
                cy += cur[1]
                x += cur[0]
                y += cur[1]
            add_seg(("Q", cur, (cx, cy), (x, y)))
            cur = (x, y)
        else:
            raise ValueError(f"commande de path non supportée : {cmd!r} dans {d[:80]}...")
    # Nettoie les marqueurs de départ et ferme les contours ouverts
    cleaned = []
    for contour in contours:
        segs = [s for s in contour if isinstance(s, tuple) and s and s[0] in ("L", "Q")]
        if not segs:
            continue
        first = segs[0][1]
        last_end = segs[-1][-1]
        if last_end != first:
            segs.append(("L", last_end, first))
        cleaned.append(segs)
    return cleaned


def sample_contour(segs, steps=24):
    pts = []
    for seg in segs:
        if seg[0] == "L":
            if not pts:
                pts.append(seg[1])
            pts.append(seg[2])
        else:
            _, p0, pc, p1 = seg
            if not pts:
                pts.append(p0)
            for k in range(1, steps + 1):
                t = k / steps
                pts.append(((1 - t) * (1 - t) * p0[0] + 2 * (1 - t) * t * pc[0] + t * t * p1[0],
                            (1 - t) * (1 - t) * p0[1] + 2 * (1 - t) * t * pc[1] + t * t * p1[1]))
    return pts


def signed_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return a / 2.0


def point_in_poly(pt, poly):
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = (x2 - x1) * (y - y1) / (y2 - y1 + 1e-18) + x1
            if x < xin:
                inside = not inside
    return inside


def clip_polygon(pts, rect):
    """Sutherland–Hodgman sur un polygone simple. rect = (x1,x2,y1,y2)."""
    def clip_edge(poly, inside_fn, intersect_fn):
        if not poly:
            return poly
        out = []
        prev = poly[-1]
        prev_in = inside_fn(prev)
        for cur in poly:
            cur_in = inside_fn(cur)
            if cur_in:
                if not prev_in:
                    out.append(intersect_fn(prev, cur))
                out.append(cur)
            elif prev_in:
                out.append(intersect_fn(prev, cur))
            prev, prev_in = cur, cur_in
        return out

    def ix(c):
        def f(p, q):
            t = (c - p[0]) / (q[0] - p[0]) if q[0] != p[0] else 0.0
            return (c, p[1] + t * (q[1] - p[1]))
        return f

    def iy(c):
        def f(p, q):
            t = (c - p[1]) / (q[1] - p[1]) if q[1] != p[1] else 0.0
            return (p[0] + t * (q[0] - p[0]), c)
        return f

    x1, x2, y1, y2 = rect
    poly = pts
    poly = clip_edge(poly, lambda p: p[0] >= x1, ix(x1))
    poly = clip_edge(poly, lambda p: p[0] <= x2, ix(x2))
    poly = clip_edge(poly, lambda p: p[1] >= y1, iy(y1))
    poly = clip_edge(poly, lambda p: p[1] <= y2, iy(y2))
    return poly


def hex_to_rgba(text, opacity=1.0):
    text = text.strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    r, g, b = (int(text[i:i + 2], 16) for i in (0, 2, 4))
    a = int(text[6:8], 16) if len(text) >= 8 else 255
    a = int(round(a * opacity))
    return (r, g, b, max(0, min(255, a)))


def parse_svg_shapes(path):
    """Retourne (largeur, hauteur, contours_par_path) où chaque path
    donne (fill_info, contours) avec contours en coordonnées locales
    SVG transformées (segments L/Q en px dans l'espace du path)."""
    tree = ET.parse(path)
    root = tree.getroot()
    width = float(re.search(r"[-0-9.]+", root.attrib.get("width", "0")).group(0))
    height = float(re.search(r"[-0-9.]+", root.attrib.get("height", "0")).group(0))
    parent = {c: p for p in root.iter() for c in p}

    gradients = {}
    for el in root.iter():
        if el.tag.endswith("}linearGradient"):
            gid = el.attrib.get("id")
            gtrans = parse_transform(el.attrib.get("gradientTransform", "matrix(1,0,0,1,0,0)")) \
                if "gradientTransform" in el.attrib else IDENT
            x1 = float(el.attrib.get("x1", 0))
            x2 = float(el.attrib.get("x2", 1))
            y1 = float(el.attrib.get("y1", 0))
            y2 = float(el.attrib.get("y2", 0))
            if y1 != y2:
                raise ValueError(f"{path}: dégradé {gid} avec y1!=y2 non supporté")
            stops = []
            for st in el:
                off = float(st.attrib.get("offset", 0))
                col = hex_to_rgba(st.attrib.get("stop-color", "#000000"),
                                  float(st.attrib.get("stop-opacity", 1)))
                stops.append((off, col))
            gradients[gid] = dict(transform=gtrans, x1=x1, x2=x2, stops=stops,
                                  spread=el.attrib.get("spreadMethod", "pad"))
        elif el.tag.endswith("}radialGradient"):
            raise ValueError(f"{path}: radialGradient non supporté par l'encodeur")

    paths = []
    for el in root.iter(SVG_NS + "path"):
        # Transform totale des ancêtres <g> (du plus proche au plus lointain)
        chain = []
        node = el
        while node in parent:
            node = parent[node]
            if node.tag.endswith("}g") and "transform" in node.attrib:
                chain.append(parse_transform(node.attrib["transform"]))
        total = IDENT
        for mat in chain:  # inner d'abord, puis outer
            total = compose(mat, total)
        contours = parse_path_d(el.attrib.get("d", ""))
        # Applique la transform totale aux points
        moved = []
        for contour in contours:
            segs = []
            for seg in contour:
                if seg[0] == "L":
                    segs.append(("L", apply_affine(total, *seg[1]), apply_affine(total, *seg[2])))
                else:
                    segs.append(("Q", apply_affine(total, *seg[1]),
                                 apply_affine(total, *seg[2]), apply_affine(total, *seg[3])))
            moved.append(segs)
        fill = el.attrib.get("fill", "#000000").strip()
        opacity = float(el.attrib.get("fill-opacity", 1))
        paths.append(dict(fill=fill, opacity=opacity, contours=moved, transform=total))
    return width, height, gradients, paths


# ----------------------------------------------------------------------
# Encodage SWF
# ----------------------------------------------------------------------

class BitWriter:
    def __init__(self):
        self.bytes = bytearray()
        self.cur = 0
        self.nbits = 0

    def write(self, value, n):
        value &= (1 << n) - 1 if n else 0
        for i in range(n - 1, -1, -1):
            self.cur = (self.cur << 1) | ((value >> i) & 1)
            self.nbits += 1
            if self.nbits == 8:
                self.bytes.append(self.cur)
                self.cur = 0
                self.nbits = 0

    def write_signed(self, value, n):
        if n:
            self.write(value & ((1 << n) - 1), n)

    def align(self):
        if self.nbits:
            self.write(0, 8 - self.nbits)

    def to_bytes(self):
        self.align()
        return bytes(self.bytes)


def signed_bits_needed(value):
    n = 1
    while not (-(1 << (n - 1)) <= value < (1 << (n - 1))):
        n += 1
    return n


def encode_rect(bw, x1, x2, y1, y2):
    n = max(signed_bits_needed(v) for v in (x1, x2, y1, y2))
    bw.write(n, 5)
    for v in (x1, x2, y1, y2):
        bw.write_signed(v, n)
    bw.align()


def encode_matrix(bw, a, b, c, d, tx, ty):
    """(a,b,c,d) linéaire SWF, (tx,ty) en twips. Ordre FFDec."""
    def raw_bits(v):
        return signed_bits_needed(int(round(v * 65536)))

    has_scale = not (a == 1.0 and d == 1.0)
    bw.write(1 if has_scale else 0, 1)
    if has_scale:
        ns = max(raw_bits(a), raw_bits(d), 1)
        bw.write(ns, 5)
        bw.write_signed(int(round(a * 65536)), ns)
        bw.write_signed(int(round(d * 65536)), ns)
    has_rot = not (b == 0.0 and c == 0.0)
    bw.write(1 if has_rot else 0, 1)
    if has_rot:
        nr = max(raw_bits(b), raw_bits(c), 1)
        bw.write(nr, 5)
        bw.write_signed(int(round(b * 65536)), nr)
        bw.write_signed(int(round(c * 65536)), nr)
    nt = max(signed_bits_needed(tx), signed_bits_needed(ty), 1)
    bw.write(nt, 5)
    bw.write_signed(tx, nt)
    bw.write_signed(ty, nt)
    bw.align()


def gradient_swf_matrix(grad, path_transform, pivot):
    """Calcule (a,b,c,d,tx,ty) SWF tel que le ratio du dégradé Flash
    égale celui du dégradé SVG (convention FFDec x1=-k, x2=+k)."""
    k = (grad["x2"] - grad["x1"]) / 2.0
    if k == 0:
        raise ValueError("dégradé avec x1==x2")
    # S (twips) -> L_px = S/20 ; canvas = L + pivot ; u = T^-1(canvas)
    a1 = (1 / TW, 0.0, 0.0, 1 / TW, pivot[0], pivot[1])
    a2 = invert(path_transform)
    a3 = invert(grad["transform"])
    factor = 16384.0 / k
    a4 = (factor, 0.0, 0.0, factor, 0.0, 0.0)
    desired = compose(a4, compose(a3, compose(a2, a1)))
    # desired(S) = Ms^-1 (S - t)  =>  Ms = desired_linear^-1, t = -Ms * desired_trans... 
    # desired(S) = Ld*S + cd ; on veut Ld*(S - t) => cd = -Ld*t => t = -Ld^-1 * cd
    ld = desired[:4]
    ld_inv = invert((ld[0], ld[1], ld[2], ld[3], 0.0, 0.0))
    ms = ld_inv
    tx, ty = apply_affine(ld_inv, -desired[4], -desired[5])
    a_ms, b_ms, c_ms, d_ms = ms[0], ms[1], ms[2], ms[3]
    return (a_ms, b_ms, c_ms, d_ms, int(round(tx)), int(round(ty)))


def encode_fill_array(fills, use_alpha):
    out = bytearray()
    n = len(fills)
    shape_num_gt1 = use_alpha  # DS3/DS4 : extension 0xff + u16
    if shape_num_gt1 and n >= 255:
        out.append(0xFF)
        out += struct.pack("<H", n)
    else:
        out.append(n)
    for fill in fills:
        if fill[0] == "solid":
            r, g, b, a = fill[1]
            out.append(0x00)
            out += bytes((r, g, b, a)) if use_alpha else bytes((r, g, b))
        elif fill[0] == "bitmap":
            # ("bitmap", type_byte, bitmap_id, (a,b,c,d,tx,ty) linéaire twips)
            _, type_byte, bid, (a_, b_, c_, d_, tx, ty) = fill
            out.append(type_byte)
            out += struct.pack("<H", bid)
            bw = BitWriter()
            encode_matrix(bw, a_, b_, c_, d_, tx, ty)
            out += bw.to_bytes()
        else:
            _, (a_, b_, c_, d_, tx, ty), stops, spread = fill
            out.append(0x10)
            bw = BitWriter()
            encode_matrix(bw, a_, b_, c_, d_, tx, ty)
            out += bw.to_bytes()
            out.append((spread << 6) | len(stops))
            for ratio, (r, g, b, al) in stops:
                out.append(ratio)
                out += bytes((r, g, b, al)) if use_alpha else bytes((r, g, b))
    return bytes(out)


def build_shape_content(cid, orig_bounds_twips, shape_num, svg_path, gradients,
                        bitmap_fills=None, no_clip=False):
    use_alpha = shape_num >= 3
    width, height, grads, paths = svg_path
    pivot = (-orig_bounds_twips[0] / TW, -orig_bounds_twips[2] / TW)
    bounds_rect_px = (orig_bounds_twips[0] / TW, orig_bounds_twips[1] / TW,
                      orig_bounds_twips[2] / TW, orig_bounds_twips[3] / TW)
    # Les pièces sont alignées par le pivot à échelle 1 : le dessin
    # peut légitimement déborder du cadre d'origine (rognage plus
    # serré sur certaines pièces TechnoNinja) et Flash dessine au-delà
    # des bornes. On ne rogne donc que les points très éloignés
    # (artefacts d'export), au-delà d'un cadre élargi d'une fois la
    # taille du canevas de chaque côté.
    clip_rect_px = (bounds_rect_px[0] - width - 20, bounds_rect_px[1] + width + 20,
                    bounds_rect_px[2] - height - 20, bounds_rect_px[3] + height + 20)
    if no_clip:
        # Géométrie générée programmatiquement (pas d'artefacts d'export) :
        # le débordement légitime du cadre est conservé tel quel.
        clip_rect_px = (-1e9, 1e9, -1e9, 1e9)
    spread_map = {"pad": 0, "reflect": 1, "repeat": 2}

    # --- styles de remplissage (dédup) ---
    fills = []
    fill_index = {}

    def style_for(p):
        fill = p["fill"]
        opacity = p["opacity"]
        if fill == "none":
            return None
        if bitmap_fills and fill in bitmap_fills:
            type_byte, bid, mat = bitmap_fills[fill]
            key = ("b", type_byte, bid, mat)
            style = ("bitmap", type_byte, bid, mat)
            if key not in fill_index:
                fill_index[key] = len(fills) + 1
                fills.append(style)
            return fill_index[key]
        if fill.startswith("url("):
            gid = fill[4:fill.index(")")].lstrip("#")
            grad = grads[gid]
            ga, gb, gc, gd = grad["transform"][:4]
            if abs(ga * gd - gb * gc) < 1e-18:
                # Dégradé dégénéré (matrice singulière, présent dans les
                # exports FFDec source) : uni = première couleur d'arrêt.
                r, g, b, a = grad["stops"][0][1]
                aa = int(round(a * opacity)) if use_alpha else 255
                rgba = (r, g, b, aa)
                key = ("s", rgba)
                style = ("solid", rgba)
                if key not in fill_index:
                    fill_index[key] = len(fills) + 1
                    fills.append(style)
                return fill_index[key]
            mat = gradient_swf_matrix(grad, p["transform"], pivot)
            stops = []
            for off, (r, g, b, a) in grad["stops"]:
                aa = int(round(a * opacity)) if use_alpha else 255
                stops.append((max(0, min(255, int(round(off * 255)))), (r, g, b, aa)))
            key = ("g", mat, tuple(stops), spread_map.get(grad["spread"], 0))
            style = ("gradient", mat, stops, spread_map.get(grad["spread"], 0))
        else:
            rgba = hex_to_rgba(fill, opacity if use_alpha else 1.0)
            if not use_alpha:
                rgba = (rgba[0], rgba[1], rgba[2], 255)
            key = ("s", rgba)
            style = ("solid", rgba)
        if key not in fill_index:
            fill_index[key] = len(fills) + 1  # indices SWF commencent à 1
            fills.append(style)
        return fill_index[key]

    # --- contours : orientation des trous + clipping si besoin ---
    def prepare_contours(p):
        contours = []
        for segs in p["contours"]:
            # vers l'espace Flash local (px) : canvas - pivot
            conv = []
            for seg in segs:
                if seg[0] == "L":
                    conv.append(("L", (seg[1][0] - pivot[0], seg[1][1] - pivot[1]),
                                 (seg[2][0] - pivot[0], seg[2][1] - pivot[1])))
                else:
                    conv.append(("Q", (seg[1][0] - pivot[0], seg[1][1] - pivot[1]),
                                 (seg[2][0] - pivot[0], seg[2][1] - pivot[1]),
                                 (seg[3][0] - pivot[0], seg[3][1] - pivot[1])))
            contours.append(conv)
        polys = [sample_contour(c) for c in contours]
        areas = [signed_area(poly) for poly in polys]
        # Orientation des contours (winding nonzero de Flash).
        # Flash additionne les windings de TOUS les contours portant le
        # même remplissage, y compris ceux d'éléments <path> distincts :
        # deux contours de sens opposés qui se chevauchent avec le même
        # remplissage créeraient un trou parasite. On normalise donc le
        # signe de chaque contour selon la parité de sa profondeur
        # d'emboîtement DANS son élément : profondeur paire -> sens
        # positif, impaire (trous) -> sens opposé. La contribution de
        # chaque élément vaut alors 0 ou 1 et l'union SVG est préservée.
        for i, segs in enumerate(contours):
            if len(polys[i]) < 3 or abs(areas[i]) < 1e-9:
                continue
            pt = polys[i][0]
            depth = sum(1 for j in range(len(contours))
                        if j != i and len(polys[j]) >= 3 and point_in_poly(pt, polys[j]))
            expected_positive = (depth % 2 == 0)
            if (areas[i] > 0) != expected_positive:
                rev = []
                for seg in reversed(segs):
                    if seg[0] == "L":
                        rev.append(("L", seg[2], seg[1]))
                    else:
                        rev.append(("Q", seg[3], seg[2], seg[1]))
                contours[i] = rev
        # Clipping uniquement pour les contours partant très loin
        # (artefacts) ; le débordement légitime du cadre est conservé.
        result = []
        for segs in contours:
            poly = sample_contour(segs)
            outside = any(x < clip_rect_px[0] or x > clip_rect_px[1] or
                          y < clip_rect_px[2] or y > clip_rect_px[3]
                          for x, y in poly)
            if not outside:
                result.append(segs)
            else:
                clipped = clip_polygon(poly[:-1] if len(poly) > 1 and poly[0] == poly[-1] else poly,
                                       clip_rect_px)
                if len(clipped) >= 3:
                    lsegs = [("L", clipped[i], clipped[(i + 1) % len(clipped)])
                             for i in range(len(clipped))]
                    result.append(lsegs)
        return result

    prepared = []
    for p in paths:
        idx = style_for(p)
        if idx is None:
            continue
        contours = prepare_contours(p)
        if contours:
            prepared.append((idx, contours))

    if not fills:
        raise ValueError("aucun remplissage dans le SVG")

    nfb = fills.__len__().bit_length()  # bits pour représenter l'indice max = len(fills)
    # bits nécessaires pour les indices 1..len(fills)
    nfb = 0
    v = len(fills)
    while v:
        nfb += 1
        v >>= 1
    nfb = max(nfb, 1)

    # --- bornes finales (union origine + géométrie encodée, en twips) ---
    xs, ys = [orig_bounds_twips[0], orig_bounds_twips[1]], [orig_bounds_twips[2], orig_bounds_twips[3]]
    for _, contours in prepared:
        for segs in contours:
            for (x, y) in sample_contour(segs, steps=16):
                xs.append(int(round(x * TW)))
                ys.append(int(round(y * TW)))
    bounds = (min(xs), max(xs), min(ys), max(ys))

    # --- encodage ---
    bw = BitWriter()
    encode_rect(bw, *bounds)
    content = bytearray()
    content += struct.pack("<H", cid)
    content += bw.to_bytes()
    content += encode_fill_array(fills, use_alpha)
    content.append(0)  # LineStyleArray : aucun style de ligne
    bw = BitWriter()
    bw.write(nfb, 4)
    bw.write(0, 4)  # NumLineBits
    for fill_idx, contours in prepared:
        for segs in contours:
            first = segs[0][1]
            mx, my = int(round(first[0] * TW)), int(round(first[1] * TW))
            mb = max(signed_bits_needed(mx), signed_bits_needed(my), 1)
            bw.write(0, 1)  # typeFlag = style change
            bw.write(0, 1)  # newStyles
            bw.write(0, 1)  # lineStyle
            bw.write(1, 1)  # fillStyle0
            bw.write(1, 1)  # fillStyle1
            bw.write(1, 1)  # moveTo
            bw.write(mb, 5)
            bw.write_signed(mx, mb)
            bw.write_signed(my, mb)
            # fill0 ET fill1 au même index : le remplissage devient
            # insensible à l'orientation du contour (et à l'ordre des
            # flags fill0/fill1, qui diffère entre spec et notre ancien
            # encodage — il causait des zones transparentes en jeu,
            # visibles comme le ciel à travers frange/gants/torse).
            bw.write(fill_idx, nfb)  # fillStyle0
            bw.write(fill_idx, nfb)  # fillStyle1
            cur = (mx, my)
            for seg in segs:
                if seg[0] == "L":
                    ex, ey = int(round(seg[2][0] * TW)), int(round(seg[2][1] * TW))
                    dx, dy = ex - cur[0], ey - cur[1]
                    if dx == 0 and dy == 0:
                        continue
                    nb = max(signed_bits_needed(dx), signed_bits_needed(dy), 2)
                    bw.write(1, 1)
                    bw.write(1, 1)  # straight
                    bw.write(nb - 2, 4)
                    bw.write(1, 1)  # general
                    bw.write_signed(dx, nb)
                    bw.write_signed(dy, nb)
                    cur = (ex, ey)
                else:
                    cx, cy = int(round(seg[2][0] * TW)), int(round(seg[2][1] * TW))
                    ex, ey = int(round(seg[3][0] * TW)), int(round(seg[3][1] * TW))
                    vals = (cx - cur[0], cy - cur[1], ex - cx, ey - cy)
                    if vals == (0, 0, 0, 0):
                        continue
                    nb = max([signed_bits_needed(v) for v in vals] + [2])
                    bw.write(1, 1)
                    bw.write(0, 1)  # quadratic
                    bw.write(nb - 2, 4)
                    for v in vals:
                        bw.write_signed(v, nb)
                    cur = (ex, ey)
    bw.write(0, 6)  # EndShapeRecord
    content += bw.to_bytes()
    return bytes(content)


# ----------------------------------------------------------------------
# Décodage (vérification) — sous-ensemble pour nos shapes encodées
# ----------------------------------------------------------------------

def _read_matrix_dec(br):
    has_scale = br.read(1)
    sx = sy = 1.0
    if has_scale:
        n = br.read(5)
        sx = br.sread(n) / 65536.0 if n else 0.0
        sy = br.sread(n) / 65536.0 if n else 0.0
    has_rot = br.read(1)
    r0 = r1 = 0.0
    if has_rot:
        n = br.read(5)
        r0 = br.sread(n) / 65536.0 if n else 0.0
        r1 = br.sread(n) / 65536.0 if n else 0.0
    nb = br.read(5)
    tx = br.sread(nb) if nb else 0
    ty = br.sread(nb) if nb else 0
    br.align()
    return (sx, sy, r0, r1, tx, ty)


def decode_shape_content(body, pos, tlen, tag_type):
    """Décode une shape et retourne le nombre de records (pour contrôle)."""
    shape_num = {2: 1, 22: 2, 32: 3, 83: 4}[tag_type]
    use_alpha = shape_num >= 3
    br = BitReader(body, pos)
    cid = br.u16()
    bounds = read_rect(br)

    def read_fill():
        t = br.u8()
        if t == 0:
            br.bytes(4 if use_alpha else 3)
            return
        if t in (0x10, 0x12, 0x13):
            _read_matrix_dec(br)
            br.read(2)
            br.read(2)
            n = br.read(4)
            for _ in range(n):
                br.u8()
                br.bytes(4 if use_alpha else 3)
            if t == 0x13:
                br.u16()
            return
        if t in (0x40, 0x41, 0x42, 0x43):
            br.u16()
            _read_matrix_dec(br)
            return
        raise ValueError(f"fill type {t:#x} non géré en vérification")

    n = br.u8()
    if shape_num > 1 and n == 0xFF:
        n = br.u16()
    for _ in range(n):
        read_fill()
    n = br.u8()
    if n == 0xFF:
        n = br.u16()
    for _ in range(n):
        br.u16()
        br.bytes(4 if use_alpha else 3)
    nfb = br.read(4)
    nlb = br.read(4)
    count = 0
    while True:
        count += 1
        if br.read(1):
            straight = br.read(1)
            nb = br.read(4) + 2
            if straight:
                if br.read(1):
                    br.sread(nb)
                    br.sread(nb)
                else:
                    vert = br.read(1)
                    br.sread(nb)
            else:
                for _ in range(4):
                    br.sread(nb)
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
                raise ValueError("newStyles non géré en vérification (nos encodages n'en émettent pas)")
        if count > 2000000:
            raise ValueError("boucle de décodage trop longue")
    return cid, bounds, count


# ----------------------------------------------------------------------
# Programme principal
# ----------------------------------------------------------------------

def main(argv):
    if len(argv) != 4:
        print(__doc__.split("Usage :")[1].split("\n")[0] if "Usage :" in __doc__ else argv[0], file=sys.stderr)
        print("usage : replace_shapes_in_swf.py <skin.swf> <dossier_svg> <sortie.swf>", file=sys.stderr)
        return 2
    in_path, shapes_dir, out_path = argv[1:4]
    info = parse_swf(in_path)
    body = info["body"]

    svg_files = {}
    for name in os.listdir(shapes_dir):
        if name.endswith(".svg") and name[:-4].isdigit():
            svg_files[int(name[:-4])] = os.path.join(shapes_dir, name)

    replacements = {}
    skipped = []
    for cid in sorted(svg_files):
        if cid in info["shapes"]:
            replacements[cid] = svg_files[cid]
        else:
            skipped.append(cid)
    if skipped:
        print(f"Ignorés (absents du SWF) : {', '.join(str(c) for c in skipped)}")
    print(f"{len(replacements)} shapes à remplacer...")

    # Nota : les mains nues 2513/2514/2547 sont absentes de ce Gfx et
    # ne sont placées par aucun sprite (vérifié dans le fichier de
    # référence Synth01) : le jeu les prend dans le fichier de base.
    # Les ajouter ici n'a aucun effet (testé en v1.1.5) ; on ne les
    # remplace donc pas dans le SWF produit.

    new_contents = {}
    for cid in sorted(replacements):
        shape = info["shapes"][cid]
        svg = parse_svg_shapes(replacements[cid])
        new_contents[cid] = build_shape_content(cid, shape["bounds"], shape["shape_num"], svg, svg[2])
    print(f"{len(new_contents)} shapes encodées.")

    # Reconstruction du corps SWF
    def encode_tag(tag_type, content):
        if len(content) < 63:
            return struct.pack("<H", (tag_type << 6) | len(content)) + content
        return (struct.pack("<H", (tag_type << 6) | 0x3F)
                + struct.pack("<I", len(content)) + content)

    out = bytearray(body[:info["header_len"]])
    for tag in info["tags"]:
        new_content = None
        if tag["type"] in (2, 22, 32):
            br = BitReader(body, tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                new_content = new_contents[cid]
        if new_content is not None:
            out += encode_tag(tag["type"], new_content)
        else:
            out += tag["raw"]

    header = b"CWS" + bytes([info["ver"]]) + struct.pack("<I", 8 + len(out))
    with open(out_path, "wb") as f:
        f.write(header)
        f.write(zlib.compress(bytes(out), 9))
    print(f"Écrit : {out_path} ({os.path.getsize(out_path)} octets)")

    # Vérification : relecture du fichier produit
    check = parse_swf(out_path)
    assert len(check["tags"]) == len(info["tags"]), \
        "nombre de tags différent après remplacement"
    verified = 0
    for tag in check["tags"]:
        if tag["type"] in (2, 22, 32):
            br = BitReader(check["body"], tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                decode_shape_content(check["body"], tag["pos"], tag["len"], tag["type"])
                verified += 1
    print(f"Vérification : {verified} shapes remplacées relues et décodées OK.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
