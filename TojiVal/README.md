# Toji Fushiguro — Val (skin TechnoNinja)

Adaptation du skin TechnoNinja de Val en **Toji Fushiguro**, d'après
`inspi toji mod.jpg` (splash de référence).

## Fichiers

- `Gfx_TechnoNinja_Toji.swf` (racine du repo) : le skin prêt à installer,
  construit sur `Gfx_TechnoNinja.swf` de base.
- `TojiVal/*.svg` : les 80 pièces redessinées/recolorées (mêmes noms et
  mêmes dimensions que `TechnoNinja/`), générées par
  `tools/build_toji_val.py`.
- `mapping.csv` : pièce → partie du rig / catégorie / adaptation.

## Rebuild

```
python3 tools/build_toji_val.py
python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal Gfx_TechnoNinja_Toji.swf
```

## Look (conforme au splash)

- **Cheveux** : noirs, masse en désordre, **frange en pointes** couvrant
  le front jusqu'au-dessus des yeux, mèches latérales (pièce 980
  redessinée ; 948 recolorée).
- **Visage** : peau de Val conservée, iris quasi noirs,
  **cicatrice au coin droit de la bouche** sur les 7 pièces de bouche.
- **Ver maudit** : violet segmenté autour du cou, petite tête avec œil
  et cornes reposant à droite (dessiné dans la pièce cheveux 980, juste
  sous le menton).
- **Torse** : t-shirt noir (torse, épaules, bras, dos).
- **Avant-bras** nus + **brassard sombre à clous** (bande sombre des
  pièces forearm avec rangée de 3 clous laiton).
- **Pantalon blanc ample** : taille (496, avec ceinture noire + nœud
  ajoutés), jambe (527) et tibias (305…465) en blanc cassé ;
  **chaussures noires** (559/609/2485).
- **Gants → brassards** sombres cuir/métal usé, disque de poignet
  bordeaux éteint.
- **Épée** : katana redessiné de zéro — lame courbée acier clair,
  garde brun sombre, manche sombre à croisillons, **pompon blanc**
  au pommeau (pièces 1/49/96).

## Notes

- Les mains nues 2513/2514/2547 et la grille FX 2546 sont absentes de
  `Gfx_TechnoNinja.swf` (le jeu les prend dans le fichier de base) :
  leurs versions recolorées sont fournies dans ce dossier mais le build
  les ignore sur cette base, comme pour Trunks/Kizaru.
- La position exacte du ver sous le menton et la longueur de la frange
  sont calibrées sur les repères de la pièce cheveux (oreille = ligne
  des yeux) : à valider en jeu, ajustables en quelques lignes dans
  `tools/build_toji_val.py` (`add_fringe_and_worm`).
