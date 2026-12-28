# KizaruVal — Kizaru transposé sur TechnoNinja

Les 40 pièces du mod **Kizaru** (« GOES OVER COMMANDO VAL », voir
[`../Kizaru/`](../Kizaru/)) adaptées au skin de base **TechnoNinja** —
même base que le mod Trunks — par la méthode de **placement exact de
sprites** utilisée pour Trunks v1.1.6+ :

`p_cible = T(p_source)` dans l'espace de la shape, avec
`T = M_TechnoNinja⁻¹ ∘ M_Commando`, où `M` sont les matrices de
placement (frame 0) des sprites `a_<Partie>_Commando` /
`a_<Partie>_TechNinja` dans les deux fichiers Gfx complets.

## Contenu

- **40 SVG** nommés par l'identifiant TechnoNinja (`980.svg` =
  `a_Hair`, `737.svg` = `a_Torso1`, …), aux dimensions exactes des
  pièces TechnoNinja d'origine. `mapping.csv` donne la correspondance.
- **`bitmaps.json`** — pour les 33 pièces texturées : identifiant du
  bitmap source, dimensions, et matrice de remplissage transposée
  (`M_cible = T ∘ M_source`, en twips). Les silhouettes portent le
  remplissage magenta `#ff00ff` = texture à appliquer.
- **`bitmapdata/<id>.bin`** — corps des tags `DefineBitsLossless2`
  source, recopiés tels quels (données zlib + pixels).

Les 7 pièces restantes (les bouches) sont vectorielles pleines.

## Cas spéciaux

- **`a_WeaponSwordLand` (1.svg)** : Commando dessine cette pièce à
  l'horizontale, TechnoNinja à la verticale (vérifié par superposition
  des silhouettes). La source est tournée de 90° autour du centre de
  sa boîte englobante avant transposition.
- **Yeux invisibles** : dans le mod source, les bitmaps des pièces
  yeux sont entièrement transparents (les lunettes sont peintes dans
  la pièce `a_Hair`). Transposé fidèlement : les yeux TechnoNinja
  deviennent invisibles sous les lunettes.
- **38 pièces TechnoNinja sans équivalent Commando** (variantes
  d'arme « poings »/gauntlets `a_WeaponFists*`) : non générées, le
  SWF construit conserve leur dessin d'origine.

## Construction du SWF

[`tools/build_kizaru_val.py`](../tools/build_kizaru_val.py) régénère
ce dossier depuis les deux Gfx ; [`tools/build_kizaru_swf.py`](../tools/build_kizaru_swf.py)
assemble [`../Gfx_TechnoNinja_Kizaru.swf`](../Gfx_TechnoNinja_Kizaru.swf) :
40 shapes remplacées + 33 tags bitmap ajoutés (nouveaux identifiants
libres, insérés juste avant la shape utilisatrice), tous les autres
tags recopiés octet pour octet. Vérification intégrée : écart
maximal de géométrie 0,025 px, matrices et textures des bitmaps
conformes au manifest.
