# TojiVal — skin Toji Fushiguro pour Val (TechnoNinja), v3

## Génération

```bash
python3 tools/build_toji_v3.py
python3 tools/replace_shapes_in_swf.py Gfx_TechnoNinja.swf TojiVal \
    Gfx_TechnoNinja_Toji.swf
```

## Principe (v3)

La v1 (recolorisation) et la v2 (redessin à main levée) ont été rejetées
après test en jeu. La v3 **transplante l'art d'un vrai skin Toji**
fourni par l'utilisateur (`Jujutsu Kaisen.bmod`, personnage RageFighter,
set « Hanbok ») dans les 80 canevas du TechnoNinja de Val. Les sprites
des deux personnages se correspondent 1:1 (mêmes noms `a_Jaw_`,
`a_Hair_`, `a_Eyes*_`, `a_Torso1_`, `a_Shin_`, ...).

Pièces sources copiées dans `../TojiSrc/` (extraction par
`tools/export_swf_shapes_svg.py`) :

- **visage** : mâchoire `214`, cheveux `264`/`262`, yeux extraits des
  pièces `290/288/280/282/284/266` (le visage 3/4 complet est filtré :
  seuls yeux+sourcils sont gardés, le nez est exclu)
- **bouches** : sourire dents + cicatrice extraits de `290` (défaut),
  `280` (KO), `282` (Hit) ; autres bouches depuis le set PrimalHeart
  `334-346` (même auteur graphique)
- **corps** : torso `254` (contient le **ver maudit** dessiné !), dos
  `252`, torso2 `250`/`248` recolorés noir (ceinture à nœud), épaule
  `256`, manche courte `258`, avant-bras `224/222/220/218` + sangle
  sombre ajoutée, taille `238`, jambe `240`, tibias `226-236` (pantalon
  blanc ample, grays recolorés blanc cassé), pieds `244/242/216`
- **katana** : `212` (a_WeaponGreat_Hanbok) — lame courbe, pompon blanc,
  manche à losanges dorés, comme la référence `toji inspi mod 2.png`
- **gants** (WeaponFists de Val, sans équivalent Hanbok) : peau claire
  + sangle sombre au poignet, silhouette de pose conservée

Les dégradés des sources sont aplatis en couleur au centroïde.
Détails et pièges documentés dans `tools/build_toji_v3.py`.
