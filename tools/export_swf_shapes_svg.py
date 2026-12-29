#!/usr/bin/env python3
"""Exporte les shapes d'un SWF (type Gfx Brawlhalla) en SVG, un fichier
<numeric_id>.svg par shape — même convention que les dossiers
`TechnoNinja/` et `Trunks inspi/` du repo.

Usage :
    python3 tools/export_swf_shapes_svg.py <fichier.swf> <dossier_sortie>
        [--all]              toutes les shapes (défaut : celles placées
                             par un sprite du tag 76, les pièces du skin)
        [--bitmaps DIR]      extrait aussi les DefineBitsLossless en PNG
        [--preview DIR]      écrit dans DIR des SVG d'aperçu où les
                             remplissages bitmap sont intégrés en image
                             clippée par la silhouette de la pièce

Produit aussi dans le dossier de sortie :
    inventaire.csv  shape -> sprite(s), dimensions, remplissages
    sprites.csv     sprite -> shape placée + matrice de placement

Les dégradés sont émis comme les exports FFDec (x1=-819.2, x2=819.2,
gradientTransform en unités userSpaceOnUse, coordonnées shape-space
dans un <g> translaté), de sorte que le résultat est compatible avec
`tools/build_trunks_val.py` / `tools/replace_shapes_in_swf.py`.

Attention, sémantique des styles SWF : un enregistrement NewStyles
REMPLACE les tableaux de remplissages/traits (les fichiers Gfx
Brawlhalla définissent souvent les styles par lots, un avant chaque
contour). Les runs sont donc résolus en objets de style au moment de
leur clôture.
"""

import csv
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R

TW = 20.0


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") or "0"


def hexcol(rgb):
    return "#%02x%02x%02x" % (rgb[0], rgb[1], rgb[2])


def decode_shape(body, pos, tag_type):
    """Décode une DefineShape* complète.

    Retourne (cid, bounds_twips, fills, lines, runs) où runs est la
    liste ordonnée des groupes de contours à style constant :
    (fill0, fill1, line, [contours]) avec fill0/fill1/line résolus en
    objets (ou None) ; chaque contour est une liste de segments
    ('M', p) / ('L', p0, p1) / ('Q', p0, ctrl, p1) en px shape-space.
    fills[i] : ('solid', rgba) |
    ('linear'|'radial', (sx,sy,r0,r1,tx,ty), focal, stops, spread) |
    ('bitmap', fill_type, bitmap_id, matrice)."""
    shape_num = {2: 1, 22: 2, 32: 3, 83: 4}[tag_type]
    use_alpha = shape_num >= 3
    br = R.BitReader(body, pos)
    cid = br.u16()
    bounds = R.read_rect(br)
    if shape_num == 4:
        # DefineShape4 : edgeBounds (2e RECT) + reserved(5) +
        # 3 flags (usesFillWindingRule, usesNonScalingStrokes,
        # usesScalingStrokes) = 1 octet.
        R.read_rect(br)
        br.read(8)
    fills = []
    lines = []

    def read_color():
        if use_alpha or shape_num == 4:
            c = br.bytes(4)
            return (c[0], c[1], c[2], c[3])  # R,G,B,A dans l'ordre du fichier
        c = br.bytes(3)
        return (c[0], c[1], c[2], 255)

    def read_one_fill():
        t = br.u8()
        if t == 0x00:
            return ("solid", read_color())
        if t in (0x10, 0x12, 0x13):
            mat = R._read_matrix_dec(br)
            # spread (2 bits), interp (2 bits), nb stops (4 bits)
            spread = br.read(2)
            br.read(2)
            ns = br.read(4)
            stops = []
            for _ in range(ns):
                off = br.u8() / 255.0
                stops.append((off, read_color()))
            focal = 0.0
            if t == 0x13:
                # FocalPoint : FIXED8 (8.8 signé, 16 bits)
                focal = br.sread(16) / 256.0
            kind = "radial" if t in (0x12, 0x13) else "linear"
            return (kind, mat, focal, stops, spread)
        if t in (0x40, 0x41, 0x42, 0x43):
            bid = br.u16()
            mat = R._read_matrix_dec(br)  # tous les fills bitmap ont une matrice
            return ("bitmap", t, bid, mat)
        raise ValueError(f"fill type {t:#x} non supporté")

    def read_fills():
        out = []
        n = br.u8()
        if shape_num > 1 and n == 0xFF:
            n = br.u16()
        for _ in range(n):
            out.append(read_one_fill())
        return out

    def read_lines():
        out = []
        n = br.u8()
        if n == 0xFF:
            n = br.u16()
        for _ in range(n):
            w = br.u16() / TW
            if shape_num == 4:
                # LINESTYLE2 : caps/joins/flags (16 bits), miter
                # éventuel, puis couleur (ou fill si hasFillFlag).
                br.read(2)            # startCapStyle
                join = br.read(2)     # joinStyle
                has_fill = br.read(1)
                br.read(1)            # noHScaleFlag
                br.read(1)            # noVScaleFlag
                br.read(1)            # pixelHintingFlag
                br.read(5)            # reserved
                br.read(1)            # noCloseFlag
                br.read(2)            # endCapStyle
                if join == 2:         # miterLimitFactor (UFIXED8)
                    br.u16()
                if has_fill:
                    out.append((w, ("fill", read_one_fill())))
                else:
                    out.append((w, read_color()))
            else:
                out.append((w, read_color()))
        return out

    fills = read_fills()
    lines = read_lines()

    nfb = br.read(4)
    nlb = br.read(4)
    runs = []
    cur_contours = []
    cur_pts = []
    cur = None
    state = [0, 0, 0]  # indices fill0, fill1, line (1-based, 0 = aucun)

    def flush_contour():
        nonlocal cur_pts
        if cur_pts:
            cur_contours.append(cur_pts)
            cur_pts = []

    def flush_run():
        nonlocal cur_contours
        flush_contour()
        if cur_contours:
            f0 = fills[state[0] - 1] if state[0] else None
            f1 = fills[state[1] - 1] if state[1] else None
            ln = lines[state[2] - 1] if state[2] else None
            runs.append((f0, f1, ln, cur_contours))
            cur_contours = []

    while True:
        if br.read(1):  # edge record
            straight = br.read(1)
            nb = br.read(4) + 2
            if straight:
                if br.read(1):
                    dx = br.sread(nb) / TW
                    dy = br.sread(nb) / TW
                    nxt = (cur[0] + dx, cur[1] + dy)
                else:
                    vert = br.read(1)
                    v = br.sread(nb) / TW
                    nxt = (cur[0], cur[1] + v) if vert else (cur[0] + v, cur[1])
                cur_pts.append(("L", cur, nxt))
                cur = nxt
            else:
                ax = br.sread(nb) / TW
                ay = br.sread(nb) / TW
                bx = br.sread(nb) / TW
                by = br.sread(nb) / TW
                c1 = (cur[0] + ax, cur[1] + ay)
                c2 = (c1[0] + bx, c1[1] + by)
                cur_pts.append(("Q", cur, c1, c2))
                cur = c2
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
                x = br.sread(mb) / TW
                y = br.sread(mb) / TW
                flush_contour()
                cur = (x, y)
                cur_pts = [("M", cur)]
            # Indices lus dans l'ordre du flux, appliqués après coup
            # (ils réfèrent aux NOUVEAUX tableaux si NewStyles est posé).
            new_f0 = br.read(nfb) if f0 else None
            new_f1 = br.read(nfb) if f1 else None
            new_ls = br.read(nlb) if ls else None
            if ns:
                flush_run()  # clôture avec les anciens tableaux
                fills = read_fills()  # REMPLACEMENT (sémantique NewStyles)
                lines = read_lines()
                nfb = br.read(4)
                nlb = br.read(4)
                state = [0, 0, 0]
            elif ((f0 and new_f0 != state[0]) or (f1 and new_f1 != state[1])
                  or (ls and new_ls != state[2])):
                # changement de style : clore le run courant AVANT
                # d'appliquer le nouveau (sinon tout le shape se retrouve
                # dans un seul run étiqueté par le dernier style lu)
                flush_run()
            if f0:
                state[0] = new_f0
            if f1:
                state[1] = new_f1
            if ls:
                state[2] = new_ls
    flush_run()
    return cid, bounds, fills, lines, runs


def contour_d(contours):
    parts = []
    for contour in contours:
        dd = ""
        for seg in contour:
            if seg[0] == "M":
                dd += f"M{fmt(seg[1][0])} {fmt(seg[1][1])} "
            elif seg[0] == "L":
                dd += f"L{fmt(seg[2][0])} {fmt(seg[2][1])} "
            else:
                dd += (f"Q{fmt(seg[2][0])} {fmt(seg[2][1])} "
                       f"{fmt(seg[3][0])} {fmt(seg[3][1])} ")
        parts.append(dd + "Z ")
    return "".join(parts)


SPREAD = {0: "pad", 1: "reflect", 2: "repeat"}


def _unfilter(data, w, h, bpp):
    """Défiltrage PNG (filtres 0-4) des lignes d'un DefineBitsLossless."""
    stride = w * bpp
    out = bytearray()
    prev = bytearray(stride)
    pos = 0
    for _y in range(h):
        ft = data[pos]
        pos += 1
        row = bytearray(data[pos:pos + stride])
        pos += stride
        if ft == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ft == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ft == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + (a + prev[i]) // 2) & 0xFF
        elif ft == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                row[i] = (row[i] + pr) & 0xFF
        out += row
        prev = row
    return bytes(out)


def parse_bitmaps(body, tags):
    """DefineBitsLossless (20) / Lossless2 (36) -> {id: PIL.Image}."""
    import zlib
    from PIL import Image
    out = {}
    for t in tags:
        if t["type"] not in (20, 36):
            continue
        br = R.BitReader(body, t["pos"])
        bid = br.u16()
        fmt = br.u8()
        w = br.u16()
        h = br.u16()
        palette = None
        if fmt == 3:
            npal = br.u8() + 1
            palette = [tuple(br.bytes(3)[::-1]) for _ in range(npal)]
            bpp = 1
        elif fmt == 4:
            bpp = 3
        elif fmt == 5:
            bpp = 4
        else:
            raise ValueError(f"bitmap {bid}: format inconnu {fmt}")
        raw = zlib.decompress(body[br.pos:t["pos"] + t["len"]])
        if len(raw) == w * h * bpp:
            pixels = raw  # lignes brutes, sans octet de filtre (variante de l'auteur)
        else:
            pixels = _unfilter(raw, w, h, bpp)
        if fmt == 5:
            # SWF lossless2 : pixels ARGB PRÉMULTIPLIÉS (alpha en tête,
            # RGB déjà multiplié par A/255). On dép-remultiplie en RGBA
            # droit. (Vérifié sur le mod Kizaru : coins (0,0,0,0)
            # transparents, dôme (255,0,0,0) = cheveux noirs opaques.)
            img = Image.frombytes("RGBA", (w, h), pixels)
            data = img.tobytes()
            out_data = bytearray(len(data))
            for i in range(0, len(data), 4):
                a = data[i]
                if a:
                    out_data[i] = min(255, (data[i + 1] * 255 + a // 2) // a)
                    out_data[i + 1] = min(255, (data[i + 2] * 255 + a // 2) // a)
                    out_data[i + 2] = min(255, (data[i + 3] * 255 + a // 2) // a)
                    out_data[i + 3] = a
            img = Image.frombytes("RGBA", (w, h), bytes(out_data))
        elif fmt == 4:
            img = Image.frombytes("RGB", (w, h), pixels).convert("RGBA")
        else:
            img = Image.frombytes("L", (w, h), pixels).convert("RGB")
            pal = []
            for r, g, b in palette:
                pal += [r, g, b]
            pal += [0] * (768 - len(pal))
            img.putpalette(pal)
            img = img.convert("RGBA")
        out[bid] = img
    return out


def shape_to_svg(cid, bounds, fills, lines, runs, bitmaps=None, embed=False):
    xmin, xmax, ymin, ymax = (v / TW for v in bounds)
    width, height = xmax - xmin, ymax - ymin
    defs = []
    grad_ids = {}

    def gradient_def(fill):
        key = repr(fill)
        if key in grad_ids:
            return grad_ids[key]
        kind, mat, focal, stops, spread = fill
        sx, sy, r0, r1, tx, ty = mat
        gname = f"gradient{len(grad_ids)}"
        # SWF (sx,sy,r0,r1,tx,ty) twips -> SVG matrix(a,b,c,d,e,f) :
        # a=sx, b=r0, c=r1, d=sy, e=tx/20, f=ty/20 ; x1/x2 = ±819.2
        m = (sx, r0, r1, sy, tx / TW, ty / TW)
        mtxt = "matrix(" + ", ".join(fmt(v) for v in m) + ")"
        stop_txt = "".join(
            f'      <stop offset="{fmt(off)}" stop-color="{hexcol(col)}"'
            + (f' stop-opacity="{fmt(col[3] / 255.0)}"' if col[3] < 255 else "")
            + "/>\n" for off, col in stops)
        if kind == "linear":
            defs.append(
                f'    <linearGradient gradientTransform="{mtxt}" '
                f'gradientUnits="userSpaceOnUse" id="{gname}" '
                f'spreadMethod="{SPREAD.get(spread, "pad")}" x1="-819.2" x2="819.2">\n'
                f"{stop_txt}    </linearGradient>")
        else:
            defs.append(
                f'    <radialGradient gradientTransform="{mtxt}" '
                f'gradientUnits="userSpaceOnUse" cx="0" cy="0" r="16384" '
                f'id="{gname}" spreadMethod="{SPREAD.get(spread, "pad")}">\n'
                f"{stop_txt}    </radialGradient>")
        grad_ids[key] = gname
        return gname

    def fill_attrs(fill):
        if fill is None:
            return 'fill="none"'
        if fill[0] == "solid":
            col = fill[1]
            s = f'fill="{hexcol(col)}"'
            if col[3] < 255:
                s += f' fill-opacity="{fmt(col[3] / 255.0)}"'
            return s
        if fill[0] == "bitmap":
            return 'fill="#ff00ff"'  # placeholder (zone texturée)
        return f'fill="url(#{gradient_def(fill)})"'

    def line_attrs(line):
        if line is None:
            return 'stroke="none"'
        w, col = line
        if w <= 0:
            return 'stroke="none"'
        s = f'stroke="{hexcol(col)}" stroke-width="{fmt(w)}"'
        if col[3] < 255:
            s += f' stroke-opacity="{fmt(col[3] / 255.0)}"'
        return s

    path_txt = []
    notes = set()
    uri_cache = {}

    def bitmap_uri(bid):
        if bid not in uri_cache:
            import base64, io
            buf = io.BytesIO()
            bitmaps[bid].save(buf, format="PNG")
            uri_cache[bid] = "data:image/png;base64," + base64.b64encode(
                buf.getvalue()).decode()
        return uri_cache[bid]

    clip_defs = []

    for fill0, fill1, line, contours in runs:
        d = contour_d(contours).rstrip()
        for fill in (fill1 if fill1 is not None else None,
                     fill0 if fill0 is not None and fill1 is None else None):
            if fill is None:
                continue
            if fill[0] == "radial":
                notes.add("dégradé radial")
            if fill[0] == "bitmap":
                bid, mat = fill[2], fill[3]
                img = bitmaps.get(bid) if bitmaps else None
                if img is not None:
                    notes.add(f"bitmap#{bid} ({img.width}x{img.height})")
                else:
                    notes.add(f"bitmap#{bid} absent du fichier (magenta)")
                if embed and img is not None:
                    sx, sy, r0, r1, tx, ty = mat
                    m = (sx / TW, r0 / TW, r1 / TW, sy / TW, tx / TW, ty / TW)
                    mtxt = "matrix(" + ", ".join(fmt(v) for v in m) + ")"
                    clip_id = f"clip{len(clip_defs)}"
                    clip_defs.append(
                        f'    <clipPath id="{clip_id}"><path d="{d}"/></clipPath>')
                    uri = bitmap_uri(bid)
                    path_txt.append(
                        f'    <g clip-path="url(#{clip_id})">'
                        f'<image href="{uri}" xlink:href="{uri}" '
                        f'width="{img.width}" height="{img.height}" '
                        f'transform="{mtxt}"/></g>')
                    continue
            stroke_part = line_attrs(line) if fill is fill1 else 'stroke="none"'
            path_txt.append(
                f'    <path d="{d}" {fill_attrs(fill)} {stroke_part}/>')
        if fill1 is None and fill0 is None and line is not None:
            path_txt.append(
                f'    <path d="{d}" fill="none" {line_attrs(line)}/>')

    lines_txt = ['<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
                 f'<svg xmlns:ffdec="https://www.free-decompiler.com/flash" '
                 f'xmlns:xlink="http://www.w3.org/1999/xlink" '
                 f'ffdec:objectType="shape" height="{fmt(height)}px" '
                 f'width="{fmt(width)}px" xmlns="http://www.w3.org/2000/svg">']
    if defs or clip_defs:
        lines_txt.append("  <defs>")
        lines_txt += defs
        lines_txt += clip_defs
        lines_txt.append("  </defs>")
    lines_txt.append(
        f'  <g transform="matrix(1.0, 0.0, 0.0, 1.0, {fmt(-xmin)}, {fmt(-ymin)})">')
    lines_txt += path_txt
    lines_txt.append("  </g>")
    lines_txt.append("</svg>")
    return "\n".join(lines_txt) + "\n", "; ".join(sorted(notes))


def sprite_names(body, tags):
    names = {}
    for t in tags:
        if t["type"] == 76:
            br = R.BitReader(body, t["pos"])
            n = br.u16()
            for _ in range(n):
                sid = br.u16()
                s = ""
                while True:
                    c = br.u8()
                    if c == 0:
                        break
                    s += chr(c)
                names[sid] = s
            break
    return names


def sprite_placements(body, tags, names):
    """sprite_id -> [(depth, shape_id, matrice (sx,sy,r0,r1,tx,ty) twips)]"""
    out = {}
    for t in tags:
        if t["type"] != 39:
            continue
        br = R.BitReader(body, t["pos"])
        sid = br.u16()
        br.u16()  # frame count
        places = []
        end_limit = t["pos"] + t["len"]
        while br.pos < end_limit:
            hdr, = struct.unpack_from("<H", body, br.pos)
            br.pos += 2
            tt, tl = hdr >> 6, hdr & 0x3F
            if tl == 0x3F:
                tl, = struct.unpack_from("<I", body, br.pos)
                br.pos += 4
            tag_end = br.pos + tl
            if tt == 0:
                break
            if tt == 26:  # PlaceObject2
                flags = br.u8()
                depth = br.u16()
                if flags & 0x20:
                    while br.u8():
                        pass
                if flags & 0x10:
                    br.u16()
                cid = br.u16() if flags & 0x02 else None
                mat = R._read_matrix_dec(br) if flags & 0x04 else None
                if cid is not None:
                    places.append((depth, cid, mat))
            br.pos = tag_end
        out[sid] = places
    return out


def main():
    if len(sys.argv) < 3 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    swf_path, outdir = sys.argv[1], sys.argv[2]
    export_all = "--all" in sys.argv
    bitmaps_dir = preview_dir = None
    args = sys.argv[3:]
    for i, a in enumerate(args):
        if a == "--bitmaps" and i + 1 < len(args):
            bitmaps_dir = args[i + 1]
        if a == "--preview" and i + 1 < len(args):
            preview_dir = args[i + 1]
    info = R.parse_swf(swf_path)
    body, tags, shapes = info["body"], info["tags"], info["shapes"]
    names = sprite_names(body, tags)
    placements = sprite_placements(body, tags, names)
    bitmaps = parse_bitmaps(body, tags)
    if bitmaps_dir:
        os.makedirs(bitmaps_dir, exist_ok=True)
        for bid, img in sorted(bitmaps.items()):
            img.save(os.path.join(bitmaps_dir, f"{bid}.png"))
        print(f"{len(bitmaps)} bitmaps extraits dans {bitmaps_dir}/")
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)

    placed = {}
    for sid, pls in placements.items():
        for depth, cid, mat in pls:
            placed.setdefault(cid, []).append((sid, names.get(sid, ""), depth, mat))

    targets = sorted(shapes) if export_all else sorted(
        cid for cid in placed if cid in shapes)
    if not targets:
        targets = sorted(shapes)

    os.makedirs(outdir, exist_ok=True)
    inv_rows = []
    for cid in targets:
        sh = shapes[cid]
        _cid, bounds, fills, lines, runs = decode_shape(
            body, sh["tag"]["pos"], sh["tag"]["type"])
        svg, notes = shape_to_svg(cid, bounds, fills, lines, runs,
                                   bitmaps=bitmaps, embed=False)
        if preview_dir:
            psvg, _ = shape_to_svg(cid, bounds, fills, lines, runs,
                                   bitmaps=bitmaps, embed=True)
            with open(os.path.join(preview_dir, f"{cid}.svg"), "w") as f:
                f.write(psvg)
        w = (bounds[1] - bounds[0]) / TW
        h = (bounds[3] - bounds[2]) / TW
        with open(os.path.join(outdir, f"{cid}.svg"), "w") as f:
            f.write(svg)
        kinds = sorted({r[1][0] if r[1] else (r[0][0] if r[0] else "none")
                        for r in runs})
        summary = ",".join(kinds)
        spr = placed.get(cid, [])
        spr_txt = ";".join(s[1] for s in spr)
        inv_rows.append([f"{cid}.svg", cid, spr_txt, f"{fmt(w)}x{fmt(h)}",
                         len(runs), summary, notes])
        print(f"{cid}.svg exporté ({fmt(w)}x{fmt(h)}, {len(runs)} paths"
              + (f", {notes}" if notes else "") + ")")

    with open(os.path.join(outdir, "inventaire.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["fichier", "shape_id", "sprites", "dimensions_px",
                     "nb_paths", "remplissages", "notes"])
        wr.writerows(inv_rows)

    with open(os.path.join(outdir, "sprites.csv"), "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["sprite_id", "sprite", "depth", "shape_id",
                     "scaleX", "scaleY", "skew1", "skew2", "tx_twips", "ty_twips"])
        for sid in sorted(placements):
            for depth, cid, mat in placements[sid]:
                if mat is None:
                    row = [sid, names.get(sid, ""), depth, cid,
                           1.0, 1.0, 0.0, 0.0, 0, 0]
                else:
                    row = [sid, names.get(sid, ""), depth, cid,
                           mat[0], mat[1], mat[2], mat[3], mat[4], mat[5]]
                wr.writerow(row)

    print(f"{len(targets)} shapes exportées dans {outdir}/")


if __name__ == "__main__":
    sys.exit(main())
