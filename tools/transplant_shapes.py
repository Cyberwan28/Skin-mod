#!/usr/bin/env python3
"""Transplante les shapes éditées d'un SWF moddé (ancien) dans le
SWF de base actuel du même fichier jeu.

Principe (même discipline que les autres constructeurs du dépôt) :
le fichier de sortie est le fichier de base actuel, octet pour
octet, sauf les tags des shapes remplacées (et les éventuels tags
bitmap ajoutés, insérés juste avant la shape utilisatrice).

Correspondance moddé -> base, au choix (--mode) :
- `id`       : même identifiant (fichiers de la même génération) ;
- `sprite`   : sprites de même nom (tag 76), frames en lockstep,
               même profondeur — paires (cid_mod, cid_base) ;
- `ko`       : comme `sprite` mais limité au sprite nommé
               `a_SmokeTrailEnd_Arcade` (effet KO « Banned »), et
               toutes ses shapes sont transplantées.

Jeu de transplantation (--filter) :
- `all`     : toute paire dont le contenu diffère ;
- `recolor` : géométrie quasi identique (bbox/aire/contours) mais
              remplissages différents (mods de recolorisation).

Les fills bitmap référencés sont transplantés aussi : bitmap
identique déjà présent dans la base -> réutilisé ; sinon nouvel
identifiant libre + tag inséré, et les références (bid) dans le
contenu de la shape sont réécrites.

Usage :
  python3 tools/transplant_shapes.py <modde.swf> <base.swf> <sortie.swf>
                                     --mode id|sprite|ko
                                     [--filter all|recolor]
                                     [--quiet]
"""

import collections
import hashlib
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E

SHAPE_NUM = {2: 1, 22: 2, 32: 3, 83: 4}
CHAR_TAGS = (2, 6, 20, 22, 32, 35, 36, 39, 46, 75, 83)


def encode_tag(tag_type, content):
    if len(content) < 63:
        return struct.pack("<H", (tag_type << 6) | len(content)) + content
    return (struct.pack("<H", (tag_type << 6) | 0x3F)
            + struct.pack("<I", len(content)) + content)


def all_placements(body, tags):
    """sid -> [frame0, frame1, ...] ; frame = {depth: (cid, matrice)}."""
    out = {}
    for t in tags:
        if t["type"] != 39:
            continue
        br = R.BitReader(body, t["pos"])
        sid = br.u16()
        br.u16()
        end = t["pos"] + t["len"]
        cur = {}
        frames = []
        while br.pos < end:
            hdr, = struct.unpack_from("<H", body, br.pos)
            br.pos += 2
            tt, tl = hdr >> 6, hdr & 0x3F
            if tl == 0x3F:
                tl, = struct.unpack_from("<I", body, br.pos)
                br.pos += 4
            te = br.pos + tl
            if tt == 1:
                frames.append(dict(cur))
            elif tt == 26:
                flags = br.u8()
                depth = br.u16()
                if flags & 0x20:
                    while br.u8():
                        pass
                if flags & 0x10:
                    br.u16()
                cid = br.u16() if flags & 0x02 else cur.get(depth, (None, None))[0]
                mat = R._read_matrix_dec(br) if flags & 0x04 else cur.get(depth, (None, None))[1]
                if cid is not None:
                    cur[depth] = (cid, mat)
            elif tt == 4:
                cid = br.u16()
                depth = br.u16()
                cur[depth] = (cid, R._read_matrix_dec(br))
            br.pos = te
        out[sid] = frames
    return out


def shape_geom_fill(body, sh, bid_hash=None):
    """(geo_fingerprint, fills_normalises, bbox, aire_totale)."""
    _c, b, sfills, sl, sruns = E.decode_shape(body, sh["tag"]["pos"], sh["tag"]["type"])

    def norm_fill(f):
        if f is None:
            return None
        if f[0] == "solid":
            return ("s", f[1])
        if f[0] in ("linear", "radial"):
            return (f[0], tuple(round(v, 3) for v in f[1]), tuple(f[3]))
        if f[0] == "bitmap":
            # f = ('bitmap', type_byte, bid, matrice) : on normalise
            # par le hash de l'image (les bids diffèrent entre fichiers).
            h = (bid_hash or {}).get(f[2])
            return ("b", f[1], h if h is not None else f[2])
        return (f[0],)

    geo = []
    fills = []
    area = 0.0
    xs, ys = [], []
    for f0, f1, ln, contours in sruns:
        fills.append((norm_fill(f0), norm_fill(f1)))
        for cont in contours:
            seglist = [s for s in cont if s[0] in ("L", "Q")]
            poly = R.sample_contour(seglist, 8)
            geo.append(tuple((round(x * 2) / 2, round(y * 2) / 2) for x, y in poly))
            area += abs(R.signed_area(poly))
            xs += [p[0] for p in poly]
            ys += [p[1] for p in poly]
    if not xs:
        return None
    gh = hashlib.md5(repr(geo).encode()).hexdigest()[:12]
    fh = hashlib.md5(repr(fills).encode()).hexdigest()[:12]
    bbox = (min(xs), min(ys), max(xs), max(ys))
    return gh, fh, bbox, area, len(geo)


def bitmap_refs(content, shape_num):
    """Localise les bid (u16) des fills bitmap dans un contenu de shape.
    Retourne [(offset_octet, bid, type_fill)]."""
    use_alpha = shape_num >= 3
    br = R.BitReader(content, 0)
    br.u16()
    R.read_rect(br)
    if shape_num == 4:
        # DefineShape4 : edgeBounds + octet de flags avant les fills.
        R.read_rect(br)
        br.read(8)
    n = br.u8()
    if shape_num > 1 and n == 0xFF:
        n = br.u16()
    refs = []
    for _ in range(n):
        t = br.u8()
        if t == 0x00:
            br.bytes(4 if use_alpha else 3)
        elif t in (0x10, 0x12, 0x13):
            R._read_matrix_dec(br)
            br.read(2)
            br.read(2)
            nstops = br.read(4)
            for _ in range(nstops):
                br.u8()
                br.bytes(4 if use_alpha else 3)
            if t == 0x13:
                br.u16()
        elif t in (0x40, 0x41, 0x42, 0x43):
            refs.append((br.pos, br.u16(), t))
            R._read_matrix_dec(br)
        else:
            raise ValueError(f"fill type {t:#x} non géré")
    return refs


def bitmap_hashes(info):
    """bid -> empreinte d'image (pour retrouver un bitmap identique).
    Lossless : pixels décodés ; JPEG : octets du payload (identité
    suffisante pour la réutilisation)."""
    body = info["body"]
    out = {}
    try:
        imgs = E.parse_bitmaps(body, info["tags"])
        for bid, img in imgs.items():
            out[bid] = hashlib.md5(repr(img.size).encode()
                                   + img.tobytes()).hexdigest()
    except Exception:
        pass
    for t in info["tags"]:
        if t["type"] in (6, 21, 35):
            br = R.BitReader(body, t["pos"])
            bid = br.u16()
            payload = body[t["pos"] + 2:t["pos"] + t["len"]]
            out.setdefault(bid, hashlib.md5(b"jpeg" + payload).hexdigest())
    return out


def correspondence(mod, base, mode, only_sprite=None):
    corr = {}
    if mode == "id":
        for cid in mod["shapes"]:
            if cid in base["shapes"]:
                corr[cid] = cid
        return corr
    mnames = E.sprite_names(mod["body"], mod["tags"])
    bnames = E.sprite_names(base["body"], base["tags"])
    minv = {v: k for k, v in mnames.items()}
    binv = {v: k for k, v in bnames.items()}
    mpl = all_placements(mod["body"], mod["tags"])
    bpl = all_placements(base["body"], base["tags"])
    names = [only_sprite] if only_sprite else sorted(set(minv) & set(binv))
    for name in names:
        msid = minv.get(name)
        bsid = binv.get(name)
        if msid is None or bsid is None:
            continue
        mf = mpl.get(msid, [])
        bf = bpl.get(bsid, [])
        for fi in range(min(len(mf), len(bf))):
            for depth, (mcid, _m) in mf[fi].items():
                if depth in bf[fi]:
                    corr[mcid] = bf[fi][depth][0]
    return corr


def fuzzy_geo_equal(a, b):
    if a is None or b is None:
        return False
    _ga, _fa, ba, aa, na = a
    _gb, _fb, bb, ab, nb = b
    if abs(na - nb) > max(2, 0.05 * na):
        return False
    for va, vb in zip(ba, bb):
        if abs(va - vb) > 3.0:
            return False
    return abs(aa - ab) <= 0.06 * max(aa, ab, 1.0)


def main(argv):
    if len(argv) < 4:
        print("usage : transplant_shapes.py <modde.swf> <base.swf> <sortie.swf>"
              " --mode id|sprite|ko [--filter all|recolor]", file=sys.stderr)
        return 2
    mod_path, base_path, out_path = argv[1:4]
    mode = "sprite"
    filt = "all"
    quiet = "--quiet" in argv
    for i, a in enumerate(argv):
        if a == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
        if a == "--filter" and i + 1 < len(argv):
            filt = argv[i + 1]
    only_sprite = "a_SmokeTrailEnd_Arcade" if mode == "ko" else None
    if mode == "ko":
        mode = "sprite"

    mod = R.parse_swf(mod_path)
    base = R.parse_swf(base_path)
    mbody, bbody = mod["body"], base["body"]
    corr = correspondence(mod, base, mode, only_sprite)

    mhash_all = bitmap_hashes(mod)
    bhash_all = bitmap_hashes(base)
    msig = {cid: shape_geom_fill(mbody, sh, mhash_all)
            for cid, sh in mod["shapes"].items()}
    bsig = {cid: shape_geom_fill(bbody, sh, bhash_all)
            for cid, sh in base["shapes"].items()}

    pairs = []
    for mcid, bcid in sorted(corr.items()):
        ms, bs = msig.get(mcid), bsig.get(bcid)
        if ms is None or bs is None:
            continue
        if ms[0] == bs[0] and ms[1] == bs[1]:
            continue  # identique
        if filt == "recolor" and not (fuzzy_geo_equal(ms, bs) and ms[1] != bs[1]):
            continue
        pairs.append((mcid, bcid))
    # Conflits : deux shapes moddées pour la même shape de base ->
    # on garde la version de la base.
    _by_bc = collections.defaultdict(set)
    for _m, _b in pairs:
        _by_bc[_b].add(_m)
    _conf = {_b for _b, _ms in _by_bc.items() if len(_ms) > 1}
    if _conf:
        pairs = [(m, b) for m, b in pairs if b not in _conf]
        if not quiet:
            print(f"conflits ignorés : {len(_conf)} shapes de base")
    pairs = sorted(set(pairs))
    if not quiet:
        print(f"{len(pairs)} shapes à transplanter "
              f"(correspondances totales : {len(corr)}, mode={mode}, filtre={filt}).")

    # Bitmaps : réutilisation si pixel-identiques, sinon copie.
    by_hash = {}
    for bid, h in bhash_all.items():
        by_hash.setdefault(h, bid)
    mhash = mhash_all
    used_ids = set()
    for t in base["tags"]:
        if t["type"] in CHAR_TAGS:
            br = R.BitReader(bbody, t["pos"])
            used_ids.add(br.u16())
    next_id = max(used_ids) + 1 if used_ids else 1

    bitmap_tags = {}   # nouveau bid -> contenu du tag bitmap
    bid_map = {}       # bid modded -> bid base

    def base_bid(mbid):
        nonlocal next_id
        if mbid in bid_map:
            return bid_map[mbid]
        h = mhash.get(mbid)
        if h is not None and h in by_hash:
            bid_map[mbid] = by_hash[h]
            return bid_map[mbid]
        # copie du tag bitmap source avec nouvel identifiant
        src_tag = None
        for t in mod["tags"]:
            if t["type"] in (6, 20, 21, 35, 36):
                br = R.BitReader(mbody, t["pos"])
                if br.u16() == mbid:
                    src_tag = t
                    break
        if src_tag is None:
            raise ValueError(f"bitmap moddé {mbid} introuvable")
        new_bid = next_id
        next_id += 1
        content = bytearray(mbody[src_tag["pos"]:src_tag["pos"] + src_tag["len"]])
        struct.pack_into("<H", content, 0, new_bid)
        bitmap_tags[new_bid] = (src_tag["type"], bytes(content))
        bid_map[mbid] = new_bid
        return new_bid

    new_contents = {}  # bcid -> (tag_type, content)
    for mcid, bcid in pairs:
        msh = mod["shapes"][mcid]
        raw = bytearray(mbody[msh["tag"]["pos"]:msh["tag"]["pos"] + msh["tag"]["len"]])
        struct.pack_into("<H", raw, 0, bcid)
        refs = bitmap_refs(bytes(raw), msh["shape_num"])
        for off, mbid, _t in refs:
            struct.pack_into("<H", raw, off, base_bid(mbid))
        new_contents[bcid] = (msh["tag"]["type"], bytes(raw))

    emitted = set()
    out = bytearray(bbody[:base["header_len"]])
    for tag in base["tags"]:
        new_content = None
        if tag["type"] in (2, 22, 32, 83):
            br = R.BitReader(bbody, tag["pos"])
            cid = br.u16()
            if cid in new_contents:
                ttype, content = new_contents[cid]
                for off, mbid, _t in bitmap_refs(content, SHAPE_NUM[ttype]):
                    if mbid in bitmap_tags and mbid not in emitted:
                        bt, bc = bitmap_tags[mbid]
                        out += encode_tag(bt, bc)
                        emitted.add(mbid)
                new_content = content
                out += encode_tag(ttype, content)
                continue
        out += tag["raw"]

    header = b"CWS" + bytes([base["ver"]]) + struct.pack("<I", 8 + len(out))
    with open(out_path, "wb") as f:
        f.write(header)
        f.write(zlib.compress(bytes(out), 9))
    if not quiet:
        print(f"Écrit : {out_path} ({os.path.getsize(out_path)} octets), "
              f"{len(bitmap_tags)} bitmaps ajoutés.")

    # Vérification : relecture + comparaison des shapes transplantées.
    check = R.parse_swf(out_path)
    assert len(check["tags"]) == len(base["tags"]) + len(bitmap_tags), \
        "nombre de tags inattendu"
    chash_all = bitmap_hashes(check)
    bad = 0
    for mcid, bcid in pairs:
        msh = mod["shapes"][mcid]
        csh = check["shapes"][bcid]
        ms = msig[mcid]
        cs = shape_geom_fill(check["body"], csh, chash_all)
        if cs is None or (cs[0], cs[1]) != (ms[0], ms[1]):
            bad += 1
            print(f"  shape base {bcid} : contenu relu différent du moddé {mcid}")
    assert bad == 0, f"{bad} shapes transplantées non conformes"
    if not quiet:
        print(f"Vérification OK : {len(pairs)} shapes transplantées conformes.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
