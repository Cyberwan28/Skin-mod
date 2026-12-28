#!/usr/bin/env python3
"""Adapte les mods de recolorisation (SWF moddés anciens, ré-encodés
par FFDec) au SWF de base actuel du même fichier jeu.

Constat mesuré : FFDec fusionne/scinde librement contours et runs
lors de la ré-exportation ; seule la RÉGION REMPLIE est préservée
(déviation géométrique nulle par contour quand la décomposition
survit). L'appariement par contours/segments est donc inopérant.
On décide par paire (sprite de même nom, même frame, même
profondeur) :

1. fills identiques (multi-ensemble des fills par contour) ->
   rien à faire ;
1bis. sprite « lockstep » (même nombre de frames, mêmes
   profondeurs par frame, matrices de placement identiques
   partout) -> transplant complet : la correspondance frame par
   frame est certaine, la shape moddée est la version de
   l'auteur de cette frame (cas typique : moddé hérité d'une
   ancienne version du jeu) ;
2. empreintes de contours égales (géométrie rééchantillonnée à
   longueur d'arc constante) -> transplant complet de la shape
   moddée ;
3. sinon, similarité de région par balayage scanline (intervalles
   remplis selon la règle de winding non nul, calcul analytique)
   >= 0,98 -> transplant complet ;
4. sinon, si la shape moddée est « simple » (<= 3 contours,
   <= 10 segments : quad/flash de remplacement de l'auteur) et
   que les bornes coïncident (±40 twips) -> transplant complet ;
5. sinon la paire est ignorée (dérive de version probable : la
   shape de la base est conservée telle quelle).

Le transplant complet copie le contenu brut de la shape moddée
(recodage accepté : même région, mêmes bornes), réécrit son cid,
et remappe les fills bitmap (réutilisation si image identique
déjà présente dans la base, sinon copie du tag bitmap insérée
avant la shape). Tous les autres tags du fichier de base restent
octet pour octet identiques.

Vérification intégrée : relecture, contenu (géométrie+fills) de
chaque shape transplantée == celui du moddé, nombre de tags ==
base + bitmaps ajoutés.

Usage :
  python3 tools/fill_transplant.py <modde.swf> <base.swf> <sortie.swf>
                                   [--dry-run] [--quiet]
"""

import collections
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import transplant_shapes as T

CHAR_TAGS = (2, 6, 20, 22, 32, 35, 36, 39, 46, 75, 83)
TW = 20
RESAMPLE_N = 24
SIM_MIN = 0.98
BOUNDS_TOL_TWIPS = 4
SIMPLE_BOUNDS_TOL = 40


def norm_fill(f, bid_hash=None):
    if f is None:
        return None
    if f[0] == "solid":
        return ("s", f[1])
    if f[0] in ("linear", "radial"):
        kind, mat, focal, stops, spread = f
        return (kind, tuple(round(v, 3) for v in mat), focal,
                tuple((round(o, 3), c) for o, c in stops), spread)
    if f[0] == "bitmap":
        h = (bid_hash or {}).get(f[2], f[2])
        return ("b", f[1], h, tuple(round(v, 3) for v in f[3]))
    return (f[0],)


def flat_contours(runs):
    """[(contour, fill0, fill1, ligne)] hors contours dégénérés (M seul)."""
    out = []
    for f0, f1, ln, contours in runs:
        for c in contours:
            if len(c) > 1:
                out.append((c, f0, f1, ln))
    return out


# ----------------------------------------------------------------------
# Empreintes de contours (chemin rapide)
# ----------------------------------------------------------------------

def resample_contour(cont):
    segs = [s for s in cont if s[0] in ("L", "Q")]
    if not segs:
        return None
    poly = R.sample_contour(segs, 8)
    cum = [0.0]
    for i in range(1, len(poly)):
        cum.append(cum[-1] + math.hypot(poly[i][0] - poly[i - 1][0],
                                        poly[i][1] - poly[i - 1][1]))
    total = cum[-1]
    if total <= 0:
        return tuple([poly[0]] * RESAMPLE_N)
    out = []
    j = 0
    for k in range(RESAMPLE_N):
        d = total * k / (RESAMPLE_N - 1)
        while j < len(cum) - 2 and cum[j + 1] < d:
            j += 1
        seglen = cum[j + 1] - cum[j]
        t = 0.0 if seglen == 0 else (d - cum[j]) / seglen
        out.append((poly[j][0] + t * (poly[j + 1][0] - poly[j][0]),
                    poly[j][1] + t * (poly[j + 1][1] - poly[j][1])))
    return tuple(out)


def fingerprint(samples):
    fwd = tuple((round(x * TW), round(y * TW)) for x, y in samples)
    return min(fwd, tuple(reversed(fwd)))


def fingerprints_of(flat):
    out = []
    for cont, _f0, _f1, _ln in flat:
        s = resample_contour(cont)
        if s is None:
            return None
        out.append(fingerprint(s))
    return collections.Counter(out)


def _tw(p):
    return (int(round(p[0] * TW)), int(round(p[1] * TW)))


def segments_multiset(flat):
    """Multi-ensemble des segments canoniques (twips, direction
    ignorée) : égalité = décomposition géométrique identique."""
    out = collections.Counter()
    for cont, _f0, _f1, _ln in flat:
        for seg in cont:
            if seg[0] == "L":
                a, b = _tw(seg[1]), _tw(seg[2])
                out[("L", a, b) if a <= b else ("L", b, a)] += 1
            elif seg[0] == "Q":
                a, c, b = _tw(seg[1]), _tw(seg[2]), _tw(seg[3])
                out[("Q", a, c, b) if (a, c, b) <= (b, c, a)
                     else ("Q", b, c, a)] += 1
    return out


# ----------------------------------------------------------------------
# Similarité de région par scanlines (winding non nul, analytique)
# ----------------------------------------------------------------------

def scanline_intervals(runs, union_bounds_px):
    xmin, xmax, ymin, ymax = union_bounds_px
    height = max(ymax - ymin, 1e-6)
    step = max(1.5, height / 200.0)
    y0 = ymin + step / 2.0
    nlines = int((ymax - y0) / step) + 1
    if nlines <= 0:
        return []
    events = [[] for _ in range(nlines)]
    for _f0, _f1, _ln, contours in runs:
        for cont in contours:
            if len(cont) <= 1:
                continue
            segs = [s for s in cont if s[0] in ("L", "Q")]
            if not segs:
                continue
            poly = R.sample_contour(segs, 14)
            if len(poly) < 2:
                continue
            pts = poly if poly[0] == poly[-1] else poly + [poly[0]]
            for i in range(len(pts) - 1):
                (x1, y1), (x2, y2) = pts[i], pts[i + 1]
                if y1 == y2:
                    continue
                delta = 1 if y2 > y1 else -1
                lo, hi = (y1, y2) if y1 < y2 else (y2, y1)
                k0 = max(0, int(math.ceil((lo - y0) / step - 1e-9)))
                k1 = min(nlines - 1, int(math.ceil((hi - y0) / step - 1e-9)) - 1)
                for k in range(k0, k1 + 1):
                    yv = y0 + k * step
                    if yv < lo or yv >= hi:
                        continue
                    t = (yv - y1) / (y2 - y1)
                    events[k].append((x1 + t * (x2 - x1), delta))
    result = []
    for ev in events:
        if not ev:
            result.append(())
            continue
        ev.sort()
        intervals = []
        winding = 0
        prev_x = None
        i = 0
        while i < len(ev):
            x = ev[i][0]
            if prev_x is not None and winding != 0 and x > prev_x:
                intervals.append((prev_x, x))
            while i < len(ev) and ev[i][0] == x:
                winding += ev[i][1]
                i += 1
            prev_x = x
        result.append(tuple(intervals))
    return result


def _seg_lengths(A, B):
    xs = sorted({x for s, e in A for x in (s, e)} |
                {x for s, e in B for x in (s, e)})
    sym = 0.0
    uni = 0.0
    ia = ib = 0
    for k in range(len(xs) - 1):
        x0, x1 = xs[k], xs[k + 1]
        if x1 <= x0:
            continue
        while ia < len(A) and A[ia][1] <= x0:
            ia += 1
        while ib < len(B) and B[ib][1] <= x0:
            ib += 1
        ina = ia < len(A) and A[ia][0] <= x0 < A[ia][1]
        inb = ib < len(B) and B[ib][0] <= x0 < B[ib][1]
        L = x1 - x0
        if ina or inb:
            uni += L
        if ina != inb:
            sym += L
    return sym, uni


def region_similarity(mruns, bruns, mbounds, bbounds):
    u = (min(mbounds[0], bbounds[0]) / TW, max(mbounds[1], bbounds[1]) / TW,
         min(mbounds[2], bbounds[2]) / TW, max(mbounds[3], bbounds[3]) / TW)
    ia = scanline_intervals(mruns, u)
    ib = scanline_intervals(bruns, u)
    sym = 0.0
    uni = 0.0
    for A, B in zip(ia, ib):
        s, un = _seg_lengths(A, B)
        sym += s
        uni += un
    if uni == 0:
        return 1.0
    return 1.0 - sym / uni


# ----------------------------------------------------------------------
# Bitmaps
# ----------------------------------------------------------------------

class BitmapMapper:
    def __init__(self, mod, base, mhash, bhash):
        self.mod = mod
        self.mhash = mhash
        self.bitmap_tags = {}
        self.bid_map = {}
        self.by_hash = {}
        for bid, h in bhash.items():
            self.by_hash.setdefault(h, bid)
        used_ids = set()
        for t in base["tags"]:
            if t["type"] in CHAR_TAGS:
                br = R.BitReader(base["body"], t["pos"])
                used_ids.add(br.u16())
        self.next_id = max(used_ids) + 1 if used_ids else 1

    def base_bid(self, mbid):
        if mbid in self.bid_map:
            return self.bid_map[mbid]
        h = self.mhash.get(mbid)
        if h is not None and h in self.by_hash:
            self.bid_map[mbid] = self.by_hash[h]
            return self.bid_map[mbid]
        mbody = self.mod["body"]
        src_tag = None
        for t in self.mod["tags"]:
            if t["type"] in (6, 20, 21, 35, 36):
                br = R.BitReader(mbody, t["pos"])
                if br.u16() == mbid:
                    src_tag = t
                    break
        if src_tag is None:
            raise ValueError(f"bitmap moddé {mbid} introuvable")
        new_bid = self.next_id
        self.next_id += 1
        content = bytearray(mbody[src_tag["pos"]:src_tag["pos"] + src_tag["len"]])
        struct.pack_into("<H", content, 0, new_bid)
        self.bitmap_tags[new_bid] = (src_tag["type"], bytes(content))
        self.bid_map[mbid] = new_bid
        return new_bid


# ----------------------------------------------------------------------
# Programme principal
# ----------------------------------------------------------------------

def main(argv):
    if len(argv) < 4:
        print("usage : fill_transplant.py <modde.swf> <base.swf> "
              "<sortie.swf> [--dry-run] [--quiet]", file=sys.stderr)
        return 2
    mod_path, base_path, out_path = argv[1:4]
    dry = "--dry-run" in argv
    quiet = "--quiet" in argv

    mod = R.parse_swf(mod_path)
    base = R.parse_swf(base_path)
    mbody, bbody = mod["body"], base["body"]
    mhash = T.bitmap_hashes(mod)
    bhash = T.bitmap_hashes(base)
    mapper = BitmapMapper(mod, base, mhash, bhash)

    corr = T.correspondence(mod, base, "sprite")

    # Sprites « lockstep » : même nom, même nombre de frames,
    # mêmes profondeurs par frame, matrices identiques partout.
    # + carte paire -> nom de sprite.
    mpl = T.all_placements(mbody, mod["tags"])
    bpl = T.all_placements(bbody, base["tags"])
    mnames = E.sprite_names(mbody, mod["tags"])
    bnames = E.sprite_names(bbody, base["tags"])
    minv = {v: k for k, v in mnames.items()}
    binv = {v: k for k, v in bnames.items()}
    lockstep = set()
    pair_sprite = {}
    for name in set(minv) & set(binv):
        mf = mpl.get(minv[name], [])
        bf = bpl.get(binv[name], [])
        is_lock = len(mf) == len(bf)
        if is_lock:
            for i in range(len(mf)):
                if set(mf[i]) != set(bf[i]):
                    is_lock = False
                    break
                for d in mf[i]:
                    ma = mf[i][d][1]
                    mb = bf[i][d][1]
                    if (ma is None) != (mb is None):
                        is_lock = False
                        break
                    if ma is not None and tuple(round(v, 3) for v in ma) != \
                            tuple(round(v, 3) for v in mb):
                        is_lock = False
                        break
                if not is_lock:
                    break
        if is_lock:
            lockstep.add(name)
        for i in range(min(len(mf), len(bf))):
            for d, (mcid2, _m) in mf[i].items():
                if d in bf[i]:
                    pair_sprite[(mcid2, bf[i][d][0])] = name
    if not quiet:
        print(f"sprites lockstep : {len(lockstep)}")

    def dec(info, cid):
        sh = info["shapes"][cid]
        return E.decode_shape(info["body"], sh["tag"]["pos"], sh["tag"]["type"])

    stats = collections.Counter()
    accepted = []
    sim_accepted_min = 1.0
    sim_rejected_max = 0.0

    for mcid, bcid in sorted(corr.items()):
        if mcid not in mod["shapes"] or bcid not in base["shapes"]:
            continue
        try:
            _c, mbounds, _mf, _ml, mruns = dec(mod, mcid)
            _c2, bbounds, _bf, _bl, bruns = dec(base, bcid)
        except Exception:
            stats["decode_fail"] += 1
            continue
        mf = flat_contours(mruns)
        bf = flat_contours(bruns)
        if not mf or not bf:
            continue
        mfillset = collections.Counter(
            (norm_fill(f0, mhash), norm_fill(f1, mhash))
            for _c, f0, f1, _l in mf)
        bfillset = collections.Counter(
            (norm_fill(f0, bhash), norm_fill(f1, bhash))
            for _c, f0, f1, _l in bf)
        if mfillset == bfillset:
            stats["identical"] += 1
            continue
        if pair_sprite.get((mcid, bcid)) in lockstep:
            accepted.append((mcid, bcid))
            stats["transplant_lockstep"] += 1
            continue
        if any(abs(a - b) > BOUNDS_TOL_TWIPS
               for a, b in zip(mbounds, bbounds)):
            stats["abort_bounds"] += 1
            # repli « simple » éventuel ci-dessous
            nsegs = sum(len(c) for c, _0, _1, _l in mf)
            if not (len(mf) <= 3 and nsegs <= 10
                    and all(abs(a - b) <= SIMPLE_BOUNDS_TOL
                            for a, b in zip(mbounds, bbounds))):
                continue
            accepted.append((mcid, bcid))
            stats["transplant_simple"] += 1
            continue
        # chemin rapide : empreintes égales
        fpm = fingerprints_of(mf)
        fpb = fingerprints_of(bf)
        if fpm is not None and fpm == fpb:
            accepted.append((mcid, bcid))
            stats["transplant_fingerprint"] += 1
            continue
        # chemin rapide : segments identiques (twips exacts)
        if segments_multiset(mf) == segments_multiset(bf):
            accepted.append((mcid, bcid))
            stats["transplant_segments"] += 1
            continue
        # similarité de région
        sim = region_similarity(mruns, bruns, mbounds, bbounds)
        if sim >= SIM_MIN:
            accepted.append((mcid, bcid))
            stats["transplant_scanline"] += 1
            sim_accepted_min = min(sim_accepted_min, sim)
            continue
        sim_rejected_max = max(sim_rejected_max, sim)
        # repli « shape simple de remplacement »
        nsegs = sum(len(c) for c, _0, _1, _l in mf)
        if len(mf) <= 3 and nsegs <= 10:
            accepted.append((mcid, bcid))
            stats["transplant_simple"] += 1
            continue
        stats["abort_similarity"] += 1

    # Conflits : deux shapes moddées correspondant à la même shape
    # de base (réutilisation différente entre versions) -> on garde
    # la version de la base pour cette shape.
    by_bc = collections.defaultdict(set)
    for mcid, bcid in accepted:
        by_bc[bcid].add(mcid)
    conflicted = {bc for bc, ms in by_bc.items() if len(ms) > 1}
    if conflicted:
        accepted = [(m, b) for m, b in accepted if b not in conflicted]
        stats["conflict_skip"] = len(conflicted)
    # dédoublonnage des paires identiques
    accepted = sorted(set(accepted))

    if not quiet:
        print(f"{len(accepted)} shapes à transplanter : " +
              ", ".join(f"{k}={v}" for k, v in sorted(stats.items())))
        print(f"similarité min acceptée (scanline) : "
              f"{sim_accepted_min if sim_accepted_min < 1 else float('nan'):.4f}, "
              f"max rejetée : {sim_rejected_max:.4f}")
    if dry:
        return 0

    new_contents = {}
    for mcid, bcid in accepted:
        msh = mod["shapes"][mcid]
        raw = bytearray(mbody[msh["tag"]["pos"]:msh["tag"]["pos"] + msh["tag"]["len"]])
        struct.pack_into("<H", raw, 0, bcid)
        refs = T.bitmap_refs(bytes(raw), msh["shape_num"])
        for off, mbid, _t in refs:
            struct.pack_into("<H", raw, off, mapper.base_bid(mbid))
        new_contents[bcid] = (msh["tag"]["type"], bytes(raw))

    emitted = set()
    out = bytearray(bbody[:base["header_len"]])
    for tag in base["tags"]:
        if tag["type"] in (2, 22, 32, 83):
            br = R.BitReader(bbody, tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                ttype, content = new_contents[cid]
                refs = T.bitmap_refs(content, T.SHAPE_NUM[ttype])
                for _off, nb_b, _t in refs:
                    if nb_b in mapper.bitmap_tags and nb_b not in emitted:
                        bt, bc_ = mapper.bitmap_tags[nb_b]
                        out += T.encode_tag(bt, bc_)
                        emitted.add(nb_b)
                out += T.encode_tag(ttype, content)
                continue
        out += tag["raw"]

    header = b"CWS" + bytes([base["ver"]]) + struct.pack("<I", 8 + len(out))
    with open(out_path, "wb") as fh:
        fh.write(header)
        fh.write(zlib.compress(bytes(out), 9))
    if not quiet:
        print(f"Écrit : {out_path} ({os.path.getsize(out_path)} octets), "
              f"{len(mapper.bitmap_tags)} bitmaps ajoutés.")

    check = R.parse_swf(out_path)
    chash = T.bitmap_hashes(check)
    assert len(check["tags"]) == len(base["tags"]) + len(mapper.bitmap_tags), \
        "nombre de tags inattendu"
    bad = 0
    for mcid, bcid in accepted:
        ms = T.shape_geom_fill(mbody, mod["shapes"][mcid], mhash)
        cs = T.shape_geom_fill(check["body"], check["shapes"][bcid], chash)
        if cs is None or (cs[0], cs[1]) != (ms[0], ms[1]):
            bad += 1
            print(f"  shape {bcid} : contenu relu != moddé {mcid}")
    assert bad == 0, f"{bad} shapes non conformes"
    if not quiet:
        print(f"Vérification OK : {len(accepted)} shapes transplantées.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
