# Toji Fushiguro — Val (skin TechnoNinja) — v2 : redessin complet

Adaptation du skin TechnoNinja de Val en **Toji Fushiguro**, d'après
`inspi toji mod.jpg` (splash de référence).

La v1 ne faisait que recolorer les silhouettes de Val. **La v2 redessine
toutes les shapes** : visage reconstruit (yeux étroits et paupières
lourdes façon Toji, mâchoire anguleuse, bouches réautorises avec
cicatrice), cheveux entièrement nouveaux, torse/costume redessinés —
dans les mêmes canevas que la base pour garder l'alignement du rig.

## Fichiers

- `Gfx_TechnoNinja_Toji.swf` (racine du repo) : le skin prêt à installer,
  construit sur `Gfx_TechnoNinja.swf` de base (76 shapes, auto-vérifiées).
- `TojiVal/*.svg` : les 80 pièces redessinées (mêmes noms et mêmes
  dimensions que `TechnoNinja/`), générées par `tools/build_toji_val.py`.
- `mapping.csv` : pièce → partie du rig / adaptation.

## Rebuild

```
python3 tools/build_toji_val.py
python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal Gfx_TechnoNinja_Toji.swf
```

## Look (conforme au splash)

- **Cheveux** : masse noire en désordre, pointes sur la couronne,
  frange longue et inégale couvrant le front, mèches latérales (980
  redessinée + ver dessous, 948 redessinée au dos).
- **Visage** : mâchoire anguleuse, yeux étroits aux paupières lourdes
  (6 variantes : calme, angry, regard latéral, vers le bas, plissés
  KO/Hit), **cicatrice au coin droit de la bouche**.
- **Ver maudit** : violet segmenté autour du cou, tête à œil et cornes
  reposant à droite (dans la pièce cheveux 980).
- **Torse** : t-shirt noir avec plis et ourlets (641/673/705/737/769),
  bras en manche courte noire + peau (801).
- **Avant-bras** nus redessinés + **brassard sombre à clous**.
- **Pantalon blanc ample** : ceinture noire à passants + bouton +
  poches (496), cuisse (527), tibias en tissu plissé avec ourlet
  (305…465) ; **chaussures noires** à semelle et lacets (559/609/2485).
- **Gants → brassards** sombres redessinés : plaque de dos, 3 sangles,
  disque bordeaux au poignet (silhouettes de pose conservées).
- **Épée** : katana courbé acier clair, garde brun sombre, manche à
  croisillons, **pompon blanc** (1/49/96).

## Notes

- Les mains nues 2513/2514/2547 et la grille FX 2546 sont absentes de
  `Gfx_TechnoNinja.swf` (le jeu les prend dans le fichier de base) :
  leurs versions redessinées sont fournies dans ce dossier mais le
  build les ignore sur cette base, comme pour Trunks/Kizaru.
- L'alignement fin du visage (yeux/mâchoire/frange) et la position du
  ver sous le menton se valident en jeu — ajustables dans
  `tools/build_toji_val.py` (`author_eye`, `author_jaw`,
  `author_hair_front`, `add_worm`).
