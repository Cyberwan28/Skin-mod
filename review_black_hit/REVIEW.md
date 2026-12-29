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

## Candidat hybride cohérent — trial de revue, non approuvé

Le candidat retenu pour la comparaison finale est `downloads-work/black-hit-coherent-TRIALS.zip`. Il contient les variantes **base** et **dash**, les rapports et six planches ; les deux versions sont des **trials non installés**.

- Méthode : timelines et shapes vectorielles anciennes transférées sélectivement pour `a_Explosion02`, FlashBang et `a_JumpDust02`, avec de nouveaux IDs ; recoloration des formes actuelles pour `a_Explosion01`, `a_Snowball_Impact` et `a_Explosion02Dragon`.
- 69 shapes anciennes insérées, 36 shapes actuelles recolorées, 308 enregistrements RGB réellement modifiés ; alpha et géométrie conservés.
- Les deux fichiers passent les contrôles de structure, références et payloads. Les 86 frames non vides des six effets sont pixel-identiques au candidat de référence prévu (AE = 0) : ancien mod recoloré pour les cinq effets avec source équivalente, et géométrie actuelle recolorée pour Dragon.
- `a_Explosion02Dragon` n'existe pas dans l'ancien mod : son rendu actuel recoloré reste un **fallback de cohérence**, pas une copie fidèle d'une source old.
- Les aperçus Ruffle statiques sont cohérents avec cette méthode, mais l'approbation visuelle finale et la validation en jeu restent nécessaires.

Les rapports et planches sont dans `review_black_hit/hybrid/`. Les anciens essais ci-dessous restent des diagnostics et ne remplacent pas ce candidat.

## Essai provisoire inclus dans les downloads

L’archive `downloads-work/black-hit-provisional-TRIAL.zip` contient une **expérience générique de silhouette**, construite à partir du trial Gold sélectif et de 74 shapes. Elle modifie 360 enregistrements RGB sans changer les contours, timelines, matrices ou alpha.

Cet essai **n’est pas une adaptation fidèle de l’ancien mod Black Hit** : il aplatit les halos clairs et ne résout pas les incompatibilités ci-dessus. Il est fourni uniquement pour comparaison visuelle et doit rester **DO NOT INSTALL** tant que les cibles et la palette ne sont pas approuvées.

Les planches `sheets/sheet_01.png` à `sheet_04.png` comparent le Gold sélectif, cet essai et l’ancien mod. Les différences de géométrie sont visibles ; elles ne sont pas des approbations.

## Essai borné `a_Explosion01` — revue vectorielle, non approuvée

Un essai séparé a été construit pour **uniquement** `a_Explosion01`, de l'ancien sprite 1990 vers le sprite 552 du fichier dash courant. Il ne constitue pas une adaptation complète du Black Hit.

- Les 14 shapes anciennes 1976–1989 sont reprises comme données vectorielles dans les shapes cibles 538–551 ; les 19 frames et les placements correspondent après normalisation des IDs.
- Les 14 shapes sont identiques à l'ancienne source octet par octet après masquage des IDs et des enregistrements de couleur. Les timelines old/cible sont identiques après cette même normalisation.
- 71 enregistrements de couleur ont été inspectés, dont **68 RGB réellement modifiés** ; les octets alpha sont conservés. La palette est une rampe de gris, encore à faire approuver.
- Les aperçus Ruffle des frames 1 à 18 ont été examinés. La frame 19 est vide dans l'ancien, la cible et l'essai : son skip est attendu. Contrairement à l'import SVG, qui a corrompu le contour/remplissage de la frame 14, cet essai vectoriel ne montre pas cette corruption.
- Cela valide une adaptation bornée du sprite, pas les autres effets ni une validation en jeu. L'import SVG reste rejeté pour ce trial tant que son problème n'est pas corrigé.

Les planches et le rapport sont dans `review_black_hit/vector_explosion01/`. Le SWF d'essai reste dans `/tmp/black-hit-svg-rebuild/explosion01-black/out/`, n'est pas emballé comme mod final, n'est pas installé et ne doit pas être copié dans le jeu sans approbation.

## Décision et limites restantes

Le candidat hybride est désormais le trial de comparaison retenu, mais il reste à approuver visuellement et à valider en jeu. La couverture des effets, la palette et le fallback Dragon ne constituent pas une approbation finale. Le prototype Unarmed `/tmp/Bones_Unarmed.remapped.swf` reste également hors de toute archive de mod.
