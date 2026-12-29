#!/usr/bin/env python3
"""Fusionne deux sorties dérivées du MÊME fichier de base (deux mods
qui partent du même SWF du jeu mais en produisant chacun leur
version) en un seul fichier contenant les changements des deux.

Décision par shape (s0=base, sA=sortie A, sB=sortie B, comparaison
sémantique géométrie+fills normalisés par hash de bitmaps) :
  - A==base                -> prendre B
  - B==base                -> prendre A
  - les deux ont changé :
      couleurs(B)==couleurs(base) et couleurs(A)!=base -> A
      couleurs(A)==couleurs(base) et couleurs(B)!=base -> B
      couleurs(A)==couleurs(B)                         -> A
      sinon CONFLIT -> A par défaut (--prefer-b pour lister des cids)
Prise depuis B = copie brute du contenu de la shape (assert : aucun
fill bitmap, sinon les bids ne seraient pas valides dans A).
Le fichier fusionné part des tags de A (bitmaps insérés par A
conservés tels quels). Auto-vérification sémantique complète.
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import replace_shapes_in_swf as R
import export_swf_shapes_svg as E
import transplant_shapes as T


def load(p):
    return R.parse_swf(p)


def sem_map(info):
    h = T.bitmap_hashes(info)
    return h, {cid: T.shape_geom_fill(info["body"], sh, h)
               for cid, sh in info["shapes"].items()}


def color_set(info, h, cid):
    sh = info["shapes"][cid]
    _c, _b, fills, _l, runs = E.decode_shape(
        info["body"], sh["tag"]["pos"], sh["tag"]["type"])
    stack = list(fills)
    for f0, f1, _ln, _ct in runs:
        for f in (f0, f1):
            if f is not None:
                stack.append(f)
    out = set()
    for f in stack:
        if f[0] == "solid":
            out.add(f[1][:3])
        elif f[0] in ("linear", "radial"):
            for _o, col in f[3]:
                out.add(col[:3])
        elif f[0] == "bitmap":
            out.add(("bmp", h.get(f[2])))
    return out


def has_bitmap(info, cid):
    sh = info["shapes"][cid]
    _c, _b, fills, _l, runs = E.decode_shape(
        info["body"], sh["tag"]["pos"], sh["tag"]["type"])
    stack = list(fills)
    for f0, f1, _ln, _ct in runs:
        for f in (f0, f1):
            if f is not None:
                stack.append(f)
    return any(f[0] == "bitmap" for f in stack)


def shape_content(info, cid):
    sh = info["shapes"][cid]
    return info["body"][sh["tag"]["pos"]:sh["tag"]["pos"] + sh["tag"]["len"]]


def main(argv):
    if len(argv) < 5:
        print("usage: merge_shape_outputs.py BASE.swf A.swf B.swf OUT.swf "
              "[--prefer-b cid,cid,...]")
        return 2
    base_p, a_p, b_p, out_p = argv[1:5]
    prefer_b = set()
    if len(argv) > 5 and argv[5] == "--prefer-b":
        prefer_b = {int(x) for x in argv[6].split(",") if x}

    base, A, B = load(base_p), load(a_p), load(b_p)
    assert set(base["shapes"]) == set(A["shapes"]) == set(B["shapes"]), \
        "les trois fichiers n'ont pas les mêmes cids de shapes"
    bh, s0 = sem_map(base)
    ah, sA = sem_map(A)
    bhB, sB = sem_map(B)

    take_b = set()
    conflicts = []
    reasons = {}
    for cid in sorted(s0):
        if sA[cid] == s0[cid]:
            if sB[cid] != s0[cid]:
                take_b.add(cid)
                reasons[cid] = "A==base -> B"
            continue
        if sB[cid] == s0[cid]:
            continue
        c0 = color_set(base, bh, cid)
        cA = color_set(A, ah, cid)
        cB = color_set(B, bhB, cid)
        if cB == c0 and cA != c0:
            reasons[cid] = "B couleurs==base -> A"
        elif cA == c0 and cB != c0:
            take_b.add(cid)
            reasons[cid] = "A couleurs==base -> B"
        elif cA == cB:
            reasons[cid] = "couleurs identiques -> A"
        else:
            conflicts.append(cid)
            if cid in prefer_b:
                take_b.add(cid)
                reasons[cid] = "CONFLIT -> B (préférence)"
            else:
                reasons[cid] = "CONFLIT -> A (défaut)"

    # sécurité : les shapes prises depuis B ne doivent référencer aucun bitmap
    for cid in take_b:
        assert not has_bitmap(B, cid), \
            f"shape {cid} prise depuis B référence un bitmap : fusion brute impossible"

    # reconstruction depuis les tags de A
    pos2cid = {sh["tag"]["pos"]: cid for cid, sh in A["shapes"].items()}
    out = bytearray(A["body"][:A["header_len"]])
    patched = set()
    for tag in A["tags"]:
        cid = pos2cid.get(tag["pos"])
        if cid is not None and cid in take_b:
            out += T.encode_tag(tag["type"], shape_content(B, cid))
            patched.add(cid)
        else:
            out += tag["raw"]
    assert patched == take_b, f"patch incomplet : {take_b - patched}"

    tmp = out_p + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(b"CWS" + bytes([A["ver"]]) + struct.pack("<I", 8 + len(out)))
        fh.write(zlib.compress(bytes(out), 9))

    # vérification : sémantique == source choisie pour chaque shape,
    # nombre de tags == A, shapes non patchées byte-identiques à A
    check = load(tmp)
    assert len(check["tags"]) == len(A["tags"]), "nombre de tags différent de A"
    ch_h, sC = sem_map(check)
    bad = 0
    for cid in s0:
        want = sB[cid] if cid in take_b else sA[cid]
        if sC[cid] != want:
            bad += 1
            print(f"  shape {cid} : sémantique fusionnée != source choisie")
        if cid not in take_b and shape_content(check, cid) != shape_content(A, cid):
            bad += 1
            print(f"  shape {cid} : modifiée hors patch")
    assert bad == 0, f"{bad} problèmes de vérification"
    os.replace(tmp, out_p)

    print(f"Fusion : {len(take_b)} shapes prises depuis B, "
          f"{len(conflicts)} conflit(s) {conflicts}")
    for cid in sorted(reasons):
        if "CONFLIT" in reasons[cid] or cid in take_b:
            print(f"  shape {cid} : {reasons[cid]}")
    print(f"Écrit : {out_p} ({os.path.getsize(out_p)} octets)")
    print("Vérification OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
