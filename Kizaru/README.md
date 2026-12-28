# Projet Kizaru — assets extraits du mod « GOES OVER COMMANDO VAL »

Source : `Kizaru (GOES OVER COMMANDO VAL).bmod` — malgré son extension,
c'est un **SWF non compressé (FWS v15)** : un Gfx partiel qui contient
les 40 sprites du skin Commando Val (`a_<Partie>_Commando`) agencés
pour le Brawlhalla Mod Loader (BModloader). Une copie renommée en
`../Gfx_Kizaru_CommandoVal.swf` est à la racine du repo.

## Contenu extrait (par `tools/export_swf_shapes_svg.py`)

- `*.svg` — les 40 pièces : **silhouettes vectorielles** de chaque
  partie du skin (un fichier par shape, mêmes noms/dimensions que les
  exports FFDec). Les zones en magenta `#ff00ff` sont des
  **remplissages bitmap** (la texture n'est pas vectorielle).
- `bitmaps/*.png` — les 33 textures des pièces (DefineBitsLossless2
  du fichier source), extraites en PNG.
- `../Kizaru_preview/*.svg` — aperçus fidèles : la même silhouette
  avec la texture intégrée en image clippée (`<image>` + `<clipPath>`),
  pour voir le rendu exact de chaque pièce.
- `inventaire.csv` — shape → sprite(s), dimensions, type de
  remplissage, bitmap associé.
- `sprites.csv` — sprite → shape placée, profondeur et matrice de
  placement (utile pour une transposition exacte vers un autre skin,
  comme pour le mod Trunks).

## Particularité de ce mod

Contrairement au mod Trunks (shapes 100 % vectorielles), les pièces
Kizaru sont des **silhouettes pleines remplies d'une texture bitmap**
à la taille exacte de la pièce (sauf les bouches, vectorielles). Le
fichier source stocke en outre les lignes des bitmaps **sans octet de
filtre PNG** (variante non standard, gérée par l'exportateur).

Conséquence pour la suite : transposer Kizaru sur un autre skin de
base (ex. TechnoNinja) demandera d'étendre l'encodeur SWF aux
remplissages bitmap (émission de DefineBitsLossless + matrices de
remplissage transposées), en plus de la transposition géométrique
exacte déjà utilisée pour Trunks. La silhouette et la texture se
transposent ensemble : même translation pour le contour et pour la
matrice du bitmap.

## Phase 2 — transposition sur TechnoNinja (faite)

Les 40 pièces sont transposées sur le skin TechnoNinja dans [`../KizaruVal/`](../KizaruVal/) (placement exact de sprites + textures bitmap réémises) et assemblées dans [`../Gfx_TechnoNinja_Kizaru.swf`](../Gfx_TechnoNinja_Kizaru.swf) par [`../tools/build_kizaru_swf.py`](../tools/build_kizaru_swf.py). Voir [`../KizaruVal/README.md`](../KizaruVal/README.md).
> Note de décodage (v1.0.3) : les textures `DefineBitsLossless2` du
> mod source sont stockées en **ARGB prémultiplié** (alpha en tête de
> pixel, couleurs déjà multipliées par l'alpha). L'exporteur les
> dé-prémultiplie désormais ; les PNG de `bitmaps/` et les aperçus de
> `Kizaru_preview/` ont été régénérés en conséquence (cheveux noirs,
> costume doré, épée jaune — l'alpha stocké 0 des texels opaques
> avait été mal interprété dans les premières versions).

