# Black Hit — revue temporaire, non approuvée

**Statut : scope inachevé. Aucun SWF original n’a été installé ou modifié.**
Les fichiers du dépôt, y compris `banned_ko-effect_07c1f`, restent intacts. Les aperçus Ruffle sont des captures statiques, pas une validation en jeu.

## Pourquoi l’ancien mod ne peut pas être importé tel quel

La source `brawlhalla_black_hit_fx/Brawlhalla Black Hit FX/SFX_1.swf` appartient à une autre version du jeu :

- elle contient 263 tags de type 36 (bitmaps), alors que la base actuelle `SFX_1.swf` n’en contient aucun ;
- `a_Explosion02Dragon` est absent de l’ancien mod ;
- `a_FlashBangExplosion` est absent de la base actuelle, tandis que l’ancien `a_FlashBangExplosion2` ne contient qu’un sprite imbriqué sans shape directe ;
- les timelines et les shapes d’`a_Explosion02` et `a_JumpDust02` diffèrent entre les deux versions ;
- dans l’inventaire des shapes examinées, une seule correspondance structurelle exacte a été trouvée : shape courante 501 ↔ shape old 383 (`a_Snowball_Impact`). Ses couleurs sont identiques, donc cette correspondance ne fournit pas une recoloration Black Hit.

Les shapes courantes **526, 533 et 536** sont partagées par `a_Explosion02` et `a_Explosion02Dragon`. Elles ne doivent pas être recopiées ou recolorées comme si chaque sprite possédait des shapes indépendantes.

## Inventaire courant (provisoire)

- `a_Explosion01` : sprite 552, 19 frames, shapes 538–551.
- `a_Explosion02` : sprite 537, 11 frames, shapes 526–536.
- `a_Explosion02Dragon` : sprite 1087, 27 frames, shapes 526, 533, 536 et 1079–1086.
- `a_FlashBangExplosion2` : sprite 525, 12 frames, shapes 513–524.
- `a_Snowball_Impact` : sprite 512, 17 frames, shapes 501–511.
- `a_JumpDust02` : sprite 1078, 18 frames, shapes 1060–1077.
- `a_FlashBangExplosion` : absent de la version courante.

L’ancien mod ne doit pas être utilisé comme base de remplacement et ses ID ne doivent pas être splicés par nom ou par position.

## Essai provisoire inclus dans les downloads

L’archive `downloads-work/black-hit-provisional-TRIAL.zip` contient une **expérience générique de silhouette**, construite à partir du trial Gold sélectif et de 74 shapes. Elle modifie 360 enregistrements RGB sans changer les contours, timelines, matrices ou alpha.

Cet essai **n’est pas une adaptation fidèle de l’ancien mod Black Hit** : il aplatit les halos clairs et ne résout pas les incompatibilités ci-dessus. Il est fourni uniquement pour comparaison visuelle et doit rester **DO NOT INSTALL** tant que les cibles et la palette ne sont pas approuvées.

Les planches `sheets/sheet_01.png` à `sheet_04.png` comparent le Gold sélectif, cet essai et l’ancien mod. Les différences de géométrie sont visibles ; elles ne sont pas des approbations.

## Décision attendue

Il faut soit une version Black Hit adaptée à la base actuelle, soit une liste explicite des effets et de la palette à appliquer. En attendant, Black Hit reste non installé, non approuvé et non fusionné. Le prototype Unarmed `/tmp/Bones_Unarmed.remapped.swf` reste également hors de toute archive de mod.
