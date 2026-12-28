#!/usr/bin/env python3
"""
Génère le mod « Trunks pour Val » (1re couleur, haut à gauche de
« trunks assets inspi.png ») au format des assets TechnoNinja.

Principe
--------
* Les fichiers de sortie portent EXACTEMENT les mêmes noms et les mêmes
  dimensions (attributs width/height) que les fichiers de « TechnoNinja/ ».
* Le dessin provient du mod Trunks de « Trunks inspi/ » (même personnage,
  Val, donc mêmes poses, mais numérotation et cadre différents car basé
  sur un autre skin de base : Synthwave Val).
* Pour chaque pièce, le contenu visible du dessin source (bbox rendue)
  est placé sur le **contenu TechnoNinja correspondant** (sa bbox),
  centres alignés, à **échelle uniforme de remplissage** :
  s = max(sx, sy) pour la tête, les cheveux, le torse, le pantalon
  et les bottes (la pièce remplit la bbox cible dans les deux axes,
  proportions préservées, débordement latéral borné) ; s = sqrt(sx·sy)
  pour l'épée et les gants. L'ancrage sur le contenu cible reproduit
  l'assemblage TechnoNinja dans les placements du jeu, y compris
  quand le cadre TechnoNinja a des marges asymétriques. Deux pièces
  (641/673, disques d'épaule) sont dessinées tournées de 90° dans le
  skin source : elles sont pivotées de 90° pour retrouver
  l'orientation verticale de la pièce Techno (vérifié par IoU des
  silhouettes, gain +0,11/+0,13 ; toutes les autres pièces sont
  optimales sans rotation). Quelques décalages ciblés (frange des
  cheveux 980 relevée au-dessus des yeux, traits 1011-1151 abaissés
  à la hauteur des yeux TechnoNinja, bouche 851 recentrée) sont
  mesurés sur les rendus et appliqués dans `OFFSETS`.
  Historique : échelle X/Y indépendante = personnage étiré (v1.0) ;
  min-fit centré = pièces rétrécies inégalement, tête longue sous la
  coupe (v1.1.1) ; alignement par le pivot à échelle 1 = pièces
  désassemblées en jeu, chaque skin plaçant ses origines différemment
  (v1.1.2, `mod result 3.png`) ; ancrage contenu->cadre à échelle
  compromis = assemblage correct, mais frange des cheveux trop basse
  sur les yeux, halo rose des gants devenu blanc, aura cyan parasite
  sur les poings chargés, disques 641/673 horizontaux (v1.1.3,
  `mod result 4.png`, comparé à `mod objectif.png`) ; ancrage
  contenu->contenu à échelle compromis = ceinture/épaules/gants
  corrigés, mais yeux toujours sous la frange, bouche au bord du
  visage et tête/corps encore trop fins (v1.1.4, `mod result 5.png`).
* Une seule palette est utilisée : la 1re couleur en haut à gauche du
  visuel (cheveux lilas, veste violette Capsule Corp, sangle bleue,
  pantalon noir, bottes dorées, peau hâlée, yeux cyan) et, pour l'épée,
  la lame argentée encadrée à gauche du visuel « trunks sword asset
  inspi.png » (lame argent/bleu clair, garde noire, poignée marron).
  Les accents synthwave du mod source (rose néon #ff28b3, cyan néon
  #5befff, manches bleu pervenche clair) sont recolorés en conséquence.

Correspondance TechnoNinja <-> Trunks inspi
--------------------------------------------
Les deux dossiers exportent les mêmes poses de Val dans le même ordre
(tri numérique). La correspondance est donc séquentielle, avec deux
corrections vérifiées visuellement et par les dimensions :
  - « Trunks inspi/1655.svg » (minuscule point rose) et
    « Trunks inspi/1741.svg » (croissant FX) n'ont pas d'équivalent
    TechnoNinja : ils sont ignorés (pas d'emplacement dans le skin de base).
  - « TechnoNinja/2513.svg », « 2514.svg » et « 2547.svg » (mains nues)
    n'ont pas d'équivalent dans le mod Trunks source : ils sont conservés
    depuis TechnoNinja et recolorés (peau Trunks, manche veste violette).
  - « TechnoNinja/2546.svg » (grille FX invisible 1220.6x506.55) est
    copié à l'identique.

Usage : python3 tools/build_trunks_val.py
Sortie : TrunksVal/*.svg (80 fichiers) + TrunksVal/mapping.csv
"""

import csv
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TECHNO = os.path.join(ROOT, "TechnoNinja")
TRUNKS = os.path.join(ROOT, "Trunks inspi")
OUT = os.path.join(ROOT, "TrunksVal")

# ----------------------------------------------------------------------
# Correspondance explicite TechnoNinja -> Trunks inspi (ou None)
# ----------------------------------------------------------------------

def sorted_svg(folder):
    return sorted(
        (f for f in os.listdir(folder) if f.endswith(".svg")),
        key=lambda x: int(x[:-4]),
    )


def build_mapping():
    techno = sorted_svg(TECHNO)
    trunks = sorted_svg(TRUNKS)
    mapping = {}
    # 0..59 : correspondance séquentielle directe (vérifiée pièce par pièce)
    for i in range(60):
        mapping[techno[i]] = trunks[i]
    # 60.. : après les deux pièces FX propres au mod Trunks
    # (1655.svg point rose, 1741.svg croissant), décalage d'un cran.
    tail = {
        "1880.svg": "1668.svg",  # manche horizontal
        "1922.svg": "1704.svg",  # manche creux
        "1962.svg": "1740.svg",  # manche horizontal (autre bras)
        "2028.svg": "1792.svg",  # gant vu de profil
        "2060.svg": "1820.svg",  # gant vu de profil
        "2092.svg": "1848.svg",  # gant de face
        "2124.svg": "1876.svg",
        "2156.svg": "1904.svg",
        "2188.svg": "1932.svg",
        "2220.svg": "1960.svg",
        "2252.svg": "1988.svg",
        "2284.svg": "2016.svg",
        "2316.svg": "2044.svg",
        "2348.svg": "2072.svg",
        "2380.svg": "2103.svg",
        "2485.svg": "2198.svg",  # petite pointe (chaussure)
        "2513.svg": None,        # main nue : pas d'équivalent Trunks
        "2514.svg": None,        # main nue : pas d'équivalent Trunks
        "2546.svg": None,        # grille FX : copie conforme
        "2547.svg": None,        # main nue : pas d'équivalent Trunks
    }
    mapping.update(tail)
    assert set(mapping) == set(techno), "correspondance incomplète"
    return mapping


# ----------------------------------------------------------------------
# Catégories (pour les règles de recoloration)
# ----------------------------------------------------------------------

SWORD = {"1.svg", "49.svg", "96.svg"}
HAIR = {"948.svg", "980.svg"}
HEAD_EYE = {
    "149.svg", "769.svg", "2485.svg",
    "833.svg", "851.svg", "867.svg", "885.svg", "903.svg", "918.svg", "931.svg",
    "1011.svg", "1039.svg", "1067.svg", "1095.svg", "1123.svg", "1151.svg",
}
BOOTS = {"305.svg", "337.svg", "369.svg", "401.svg", "433.svg", "465.svg"}
PANTS = {"496.svg", "527.svg", "559.svg", "609.svg"}
TORSO = {"177.svg", "209.svg", "241.svg", "273.svg", "641.svg", "673.svg",
         "705.svg", "737.svg", "801.svg"}
BARE_HANDS = {"2513.svg", "2514.svg", "2547.svg"}
GLOVES = {
    "1208.svg", "1240.svg", "1272.svg", "1304.svg", "1336.svg", "1368.svg",
    "1400.svg", "1432.svg", "1464.svg", "1496.svg", "1528.svg", "1560.svg",
    "1592.svg", "1624.svg", "1656.svg", "1688.svg", "1720.svg", "1752.svg",
    "1784.svg", "1816.svg", "1848.svg", "1880.svg", "1922.svg", "1962.svg",
    "2028.svg", "2060.svg", "2092.svg", "2124.svg", "2156.svg", "2188.svg",
    "2220.svg", "2252.svg", "2284.svg", "2316.svg", "2348.svg", "2380.svg",
}


def category(target):
    for name, group in (
        ("sword", SWORD), ("hair", HAIR), ("eye", HEAD_EYE),
        ("boots", BOOTS), ("pants", PANTS), ("torso", TORSO),
        ("bare_hands", BARE_HANDS), ("gloves", GLOVES),
    ):
        if target in group:
            return name
    return "other"


# ----------------------------------------------------------------------
# Palette — 1re couleur en haut à gauche du visuel Trunks
# ----------------------------------------------------------------------
# Cheveux lilas (#99c0eb -> #615d9d, source), veste violette
# (#523ee7 / #392d8d, source), sangle bleue (#38b6e8), yeux cyan (#22c8dc),
# peau hâlée (#ce8866 / #a46251, source), bottes dorées (#c99631 / #a06c1a,
# source), pantalon noir (#161221 / #1d1d23, source), épée argentée
# (#d7e4f5 / #7d89ad), aura d'énergie bleue (#35bfe8).

# Remplacements communs (suppression du synthwave)
COMMON = {
    "#ff28b3": "#eef0ff",   # rose néon -> blanc lavande (garniture)
    "#d66fc3": "#392d8d",   # rose clair néon -> violet veste (ombre)
    "#994c75": "#352248",   # rose sombre -> violet sombre
    "#5befff": "#38b6e8",   # cyan néon -> bleu sangle
    "#ccffff": "#38b6e8",
    "#ff0000": "#eef0ff",   # reliquat rouge -> blanc lavande
}

CATEGORY_MAPS = {
    # Lame argentée (épée encadrée du visuel sword) ; l'aura rose du
    # fichier 62.svg devient une aura bleue.
    "sword": {
        "#99c0eb": "#d7e4f5",
        "#615d9d": "#7d89ad",
        "#ff28b3": "#35bfe8",
        "#d66fc3": "#35bfe8",
        "#994c75": "#1d7fb8",
        "#5befff": "#38b6e8",
    },
    # Yeux cyan du 1er colorway (jamais roses).
    "eye": {
        "#ff28b3": "#22c8dc",
        "#5befff": "#22c8dc",
    },
    # Gants noirs + manche veste : le dégradé pervenche synthwave
    # (#99c0eb -> #615d9d) devient le dégradé violet de la veste.
    "gloves": {
        "#99c0eb": "#523ee7",
        "#615d9d": "#392d8d",
        "#97bce8": "#7a68ff",
        "#727ba7": "#392d8d",
        "#d66fc3": "#392d8d",
        "#994c75": "#352248",
        # Halo rose synthwave -> violet très sombre (gant noir) :
        # surtout pas blanc lavande, qui produisait un gros poing
        # blanc en jeu (v1.1.3, mod result 4.png).
        "#ff28b3": "#2e2a39",
        "#5befff": "#38b6e8",
        "#ff0000": "#2e2a39",
        # Reflets blancs des gants -> gris violet d'ombrage : en blanc
        # pur ils formaient un gros poing blanc en jeu (v1.1.3).
        "#ffffff": "#767c99",
        "#f5fcff": "#767c99",
        "#eef0ff": "#767c99",
    },
    # Torse / épaules / taille : veste violette déjà en place,
    # seul le reflet pervenche devient un reflet violet clair.
    "torso": {
        "#99c0eb": "#7a68ff",
        "#5befff": "#38b6e8",
        "#ccffff": "#38b6e8",
        # Garniture rose synthwave -> violet veste sombre (pas blanc).
        "#ff28b3": "#392d8d",
    },
    # Mains nues (depuis TechnoNinja) : peau Trunks hâlée + dos de
    # main en gant noir (objectif : gant noir, pas bleu pervenche).
    "bare_hands": {
        "#ffcc99": "#ce8866",
        "#ff926c": "#a46251",
        "#54abeb": "#161221",
        "#bffffc": "#2e2a39",
    },
    # boots / pants / hair : palette source déjà conforme, on ne
    # retire que les reliquats synthwave éventuels (COMMON).
    "hair": {},
    "boots": {},
    "pants": {},
    "other": {},
}


# Pièces « poing chargé » : dans le mod source, le poing (gant clair
# pervenche) est entouré d'un halo violet. Pour le 1er colorway, le
# poing devient un gant noir et le halo devient noir/violet sombre
# comme le gant (objectif : gant noir uni). L'aura cyan utilisée en
# v1.1.3 produisait un contour cyan parasite en jeu, ces pièces
# étant aussi utilisées dans la pose d'attente (mod result 4.png).
SPECIAL_MAPS = {
    "1208.svg": {
        "#99c0eb": "#1d1d23",
        "#392d8d": "#2e2a39",
        "#523ee7": "#161221",
    },
    "2156.svg": {
        "#99c0eb": "#2e2a39",
        "#615d9d": "#161221",
        "#392d8d": "#0b0b0b",
        "#523ee7": "#161221",
    },
}

# Pièces dessinées tournées de 90° dans le skin source par rapport à
# la pièce TechnoNinja (disques d'épaule horizontaux dans la source,
# dômes verticaux chez TechnoNinja). Rotation vérifiée par IoU des
# silhouettes (rendus resvg) : 641 +0,11, 673 +0,13, toutes les
# autres pièces optimales à 0°. Angle SVG (positif = sens horaire
# visuel, système y vers le bas).
ROTATIONS_DEG = {
    "641.svg": 90,
    "673.svg": 90,
}

# Décalages ciblés (dx, dy) en unités du cadre cible, appliqués après
# l'ancrage centre-à-centre. Mesurés sur les rendus (resvg) :
# - 980 : la frange centrale source descend à ~96 % du cadre contre
#   ~55 % chez TechnoNinja (la bbox Techno est tirée vers le bas par
#   la queue de cheval latérale, pas par la frange) : on relève les
#   cheveux de 36 unités pour dégager les yeux.
# - 1011-1151 : le centroïde des yeux/sourcils source est à ~47 % de
#   la hauteur du cadre contre ~51 % chez TechnoNinja : on abaisse
#   les traits de 1,6 unité.
# - 851 : la bouche est repoussée vers le bord du visage ; on la
#   recentre de 1,5 unité vers la gauche.
OFFSETS = {
    "980.svg": (0.0, -36.0),
    "851.svg": (-1.5, 0.0),
    "1011.svg": (0.0, 1.6),
    "1039.svg": (0.0, 1.6),
    "1067.svg": (0.0, 1.6),
    "1095.svg": (0.0, 1.6),
    "1123.svg": (0.0, 1.6),
    "1151.svg": (0.0, 1.6),
}


def recolor(svg_text, cat, target=""):
    mapping = dict(COMMON)
    mapping.update(CATEGORY_MAPS.get(cat, {}))
    mapping.update(SPECIAL_MAPS.get(target, {}))

    def repl(match):
        attr, color = match.group(1), match.group(2)
        new = mapping.get(color.lower())
        return f'{attr}="{new}"' if new else match.group(0)

    return re.sub(
        r'(fill|stroke|stop-color)="(#[0-9a-fA-F]{3,8})"', repl, svg_text
    )


# ----------------------------------------------------------------------
# Bbox visible (échantillonnage des paths, clippée au cadre source)
# ----------------------------------------------------------------------

TOKEN_RE = re.compile(r"[MLQZHVCAmlqzhvca]|-?\d+\.?\d*(?:e-?\d+)?")


def path_points(d, steps=32):
    tokens = TOKEN_RE.findall(d)
    pts, cur, start, cmd, i = [], (0.0, 0.0), (0.0, 0.0), None, 0

    def num():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    while i < len(tokens):
        if re.match(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                cur = start
                pts.append(cur)
                continue
        if cmd in ("M", "m"):
            x, y = num(), num()
            if cmd == "m":
                x += cur[0]; y += cur[1]
            cur = start = (x, y)
            pts.append(cur)
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x, y = num(), num()
            if cmd == "l":
                x += cur[0]; y += cur[1]
            cur = (x, y)
            pts.append(cur)
        elif cmd in ("Q", "q"):
            cx, cy, x, y = num(), num(), num(), num()
            if cmd == "q":
                cx += cur[0]; cy += cur[1]; x += cur[0]; y += cur[1]
            x0, y0 = cur
            for k in range(steps + 1):
                t = k / steps
                pts.append((
                    (1 - t) * (1 - t) * x0 + 2 * (1 - t) * t * cx + t * t * x,
                    (1 - t) * (1 - t) * y0 + 2 * (1 - t) * t * cy + t * t * y,
                ))
            cur = (x, y)
        elif cmd in ("H", "h"):
            x = num()
            cur = (x + (cur[0] if cmd == "h" else 0), cur[1])
            pts.append(cur)
        elif cmd in ("V", "v"):
            y = num()
            cur = (cur[0], y + (cur[1] if cmd == "v" else 0))
            pts.append(cur)
        else:  # commande non gérée (absente des fichiers FFDec)
            i += 1
    return pts


def svg_size(text):
    w = re.search(r'\bwidth="([\d.]+)px"', text).group(1)
    h = re.search(r'\bheight="([\d.]+)px"', text).group(1)
    return w, h


def pivot_of(text):
    """Pivot (origine du rig) d'un export FFDec : la translation du
    `<g>` englobant, en coordonnées canvas. (0, 0) si absent."""
    m = re.search(r'<g transform="matrix\(([^)]+)\)">', text)
    if not m:
        return (0.0, 0.0)
    parts = [float(v.strip()) for v in m.group(1).split(",")]
    assert parts[0] == parts[3] == 1.0 and parts[1] == parts[2] == 0.0, parts
    return (parts[4], parts[5])


def visible_bbox(text):
    """BBox du contenu visible : points des paths (transform du <g>
    inclus), clippés au rectangle du cadre [0..W]x[0..H]."""
    ws, hs = (float(v) for v in svg_size(text))
    m = re.search(r'<g transform="matrix\(([^)]+)\)">', text)
    tx = ty = 0.0
    if m:
        parts = [float(v.strip()) for v in m.group(1).split(",")]
        assert parts[0] == parts[3] == 1.0 and parts[1] == parts[2] == 0.0, parts
        tx, ty = parts[4], parts[5]
    xs, ys = [], []
    for d in re.findall(r'\sd="([^"]+)"', text):
        for x, y in path_points(d):
            x, y = x + tx, y + ty
            if 0.0 <= x <= ws and 0.0 <= y <= hs:
                xs.append(x)
                ys.append(y)
    if not xs:
        return 0.0, 0.0, ws, hs
    return min(xs), min(ys), max(xs), max(ys)


# ----------------------------------------------------------------------
# Génération
# ----------------------------------------------------------------------

def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") or "0"


def main():
    mapping = build_mapping()
    os.makedirs(OUT, exist_ok=True)
    rows = []

    for target in sorted(mapping, key=lambda x: int(x[:-4])):
        techno_text = open(os.path.join(TECHNO, target)).read()
        tw_s, th_s = svg_size(techno_text)  # chaînes exactes d'origine
        tw, th = float(tw_s), float(th_s)
        source_name = mapping[target]
        cat = category(target)

        if target == "2546.svg":
            # Grille FX invisible : copie conforme, aucun dessin à adapter.
            open(os.path.join(OUT, target), "w").write(techno_text)
            rows.append((target, "(copie TechnoNinja, grille FX)",
                         tw_s, th_s, cat, "copie conforme"))
            continue

        if source_name:
            src_text = open(os.path.join(TRUNKS, source_name)).read()
            origin = f"Trunks inspi/{source_name}"
        else:
            src_text = techno_text
            origin = f"TechnoNinja/{target} (recoloré)"

        # Contenu source (g + defs), recoloré selon la catégorie.
        svg_end = re.search(r"<svg[^>]*>", src_text).end()
        inner = src_text[svg_end: src_text.rindex("</svg>")]
        inner = recolor(inner, cat, target).strip()

        # Ancrage sur le contenu cible : le centre de la bbox visible
        # source (éventuellement tournée) est aligné sur le centre de
        # la bbox visible TechnoNinja, à échelle uniforme
        # s = sqrt(sx·sy) du contenu (voir docstring). La rotation
        # éventuelle (641/673) est appliquée autour du centre source.
        sb0, sb1, sb2, sb3 = visible_bbox(src_text)
        tb0, tb1, tb2, tb3 = visible_bbox(techno_text)
        scx, scy = (sb0 + sb2) / 2, (sb1 + sb3) / 2
        tcx, tcy = (tb0 + tb2) / 2, (tb1 + tb3) / 2
        angle = ROTATIONS_DEG.get(target, 0)
        rad = angle * 3.141592653589793 / 180.0
        cos_a, sin_a = round(math.cos(rad)), round(math.sin(rad))
        swd, sht = sb2 - sb0, sb3 - sb1
        if angle % 180:
            swd, sht = sht, swd
        twd, thd = tb2 - tb0, tb3 - tb1
        sx_fill = twd / swd if swd > 0 and twd > 0 else 1.0
        sy_fill = thd / sht if sht > 0 and thd > 0 else 1.0
        # Remplissage max pour tête/cheveux/torse/pantalon/bottes
        # (pièces plus larges, comme l'objectif) ; compromis sqrt
        # pour l'épée et les gants.
        if cat in ("sword", "gloves"):
            s = (sx_fill * sy_fill) ** 0.5
        else:
            s = max(sx_fill, sy_fill)
        a_, b_, c_, d_ = s * cos_a, s * sin_a, -s * sin_a, s * cos_a
        tx = tcx - (a_ * scx + c_ * scy)
        ty = tcy - (b_ * scx + d_ * scy)
        odx, ody = OFFSETS.get(target, (0.0, 0.0))
        tx += odx
        ty += ody

        svg_tag = re.search(r"<svg[^>]*>", techno_text).group(0)
        out_text = (
            '<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
            f"{svg_tag}\n"
            f'  <g transform="matrix({fmt(a_)}, {fmt(b_)}, {fmt(c_)}, '
            f'{fmt(d_)}, {fmt(tx)}, {fmt(ty)})">\n'
            f"    {inner}\n"
            "  </g>\n"
            "</svg>\n"
        )
        open(os.path.join(OUT, target), "w").write(out_text)
        rot_note = f", tourné {angle}°" if angle else ""
        off_note = f", décalage ({odx:g}, {ody:g})" if (odx or ody) else ""
        rows.append((target, origin, tw_s, th_s, cat,
                     f"ancrage contenu cible, échelle {s:.4f}{rot_note}{off_note}"))

    with open(os.path.join(OUT, "mapping.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fichier (TechnoNinja)", "source du dessin",
                    "width", "height", "catégorie", "adaptation"])
        w.writerows(rows)

    print(f"{len(rows)} fichiers générés dans TrunksVal/")


if __name__ == "__main__":
    sys.exit(main())
