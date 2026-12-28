# KizaruVal — Kizaru transposé sur TechnoNinja

Les 40 pièces du mod **Kizaru** (« GOES OVER COMMANDO VAL », voir
[`../Kizaru/`](../Kizaru/)) adaptées au skin de base **TechnoNinja** —
même base que le mod Trunks — par la méthode de **placement exact de
sprites** utilisée pour Trunks v1.1.6+ :

`p_cible = T(p_source)` dans l'espace de la shape, avec
`T = M_TechnoNinja⁻¹ ∘ M_Commando`, où `M` sont les matrices de
placement (frame 0) des sprites `a_<Partie>_Commando` /
`a_<Partie>_TechNinja` dans les deux fichiers Gfx complets.

## Textures vectorisées (important)

Les pièces Kizaru sont des silhouettes remplies d'une texture bitmap.
Or le moteur du jeu recolorise les palettes (couleur d'équipe /
adversaire) en remplaçant les couleurs de remplissage **vectoriel**
exactes définies par le skin de base, et il **ignore les fills
bitmap** : en jeu, un skin à textures bitmap devient invisible dès
qu'on change de couleur (constaté en test : tout disparaît sauf les
pièces d'origine restées vectorielles).

Les textures sont donc **vectorisées** par
[`tools/build_kizaru_val.py`](../tools/build_kizaru_val.py) : chaque
texture est quantifiée (≤ 256 couleurs), découpée en rectangles de
couleur constante (rectangulation horizontale + fusion verticale),
puis transportée par `T ∘ M_source` comme la silhouette.

**Décodage des textures** : les `DefineBitsLossless2` du mod source
stockent des pixels **ARGB prémultipliés** (alpha en tête, RGB déjà
multiplié par l'alpha) — l'exporteur les dé-prémultiplie
(`tools/export_swf_shapes_svg.py`). C'était la cause des versions
1.0.1/1.0.2 ratées (cheveux absents, couleurs fausses partout) : la
masse des cheveux et les rayures sombres du costume sont dans les
texels d'alpha stocké 0/opaque mal interprétés au départ.

**Alpha réel conservé** (seaux de 1/255, pas de forçage) : avec le
bon décodage ARGB, l'alpha des texels est celui voulu par l'auteur
— zone transparente du front entre les cheveux et les lunettes,
halo lumineux de l'épée, bords doux. Le forcer à opaque (v1.0.3)
transformait ces texels mous en taches noires sur le front et en
halo jaune solide et flou sur l'épée. Les textures entièrement
transparentes (les yeux) restent invisibles, comme dans le source.

Le rendu en couleur classique correspond ainsi à celui de la v1.0.0
(bitmap), et la pièce reste visible sur toutes les palettes (les
couleurs sans correspondance exacte avec celles du skin de base ne
sont simplement pas recolorisées, comme pour le mod Trunks).

## Contenu

- **40 SVG** nommés par l'identifiant TechnoNinja (`980.svg` =
  `a_Hair`, `737.svg` = `a_Torso1`, …), aux dimensions exactes des
  pièces TechnoNinja d'origine. `mapping.csv` donne la correspondance.
- Les 7 bouches sont vectorielles pleines (déjà le cas dans le mod
  source) ; les 33 autres pièces portent la texture vectorisée.

## Cas spéciaux

- **`a_WeaponSwordLand` (1.svg)** : Commando dessine cette pièce à
  l'horizontale, TechnoNinja à la verticale (vérifié par superposition
  des silhouettes). La source est tournée de 90° autour du centre de
  sa boîte englobante avant transposition.
- **Yeux invisibles** : dans le mod source, les bitmaps des pièces
  yeux sont entièrement transparents (les lunettes sont peintes dans
  la pièce `a_Hair`). Transposé fidèlement : silhouettes alpha 0,
  les yeux TechnoNinja deviennent invisibles sous les lunettes.
- **38 pièces TechnoNinja sans équivalent Commando** (variantes
  d'arme « poings »/gauntlets `a_WeaponFists*`) : non générées, le
  SWF construit conserve leur dessin d'origine.

## Construction du SWF

[`tools/build_kizaru_val.py`](../tools/build_kizaru_val.py) régénère
ce dossier depuis les deux Gfx ; [`tools/build_kizaru_swf.py`](../tools/build_kizaru_swf.py)
assemble [`../Gfx_TechnoNinja_Kizaru.swf`](../Gfx_TechnoNinja_Kizaru.swf) :
exactement 40 tags shapes remplacés, tous les autres tags recopiés
octet pour octet. Vérification intégrée : aucun remplissage bitmap
résiduel, écart maximal de géométrie 0,025 px.
