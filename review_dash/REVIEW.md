# Dash / double jump / dodge — revue temporaire

**Statut : aucune approbation et aucune installation.** Les SWF suivis du dépôt n’ont pas été modifiés. Les deux versions Gold sont uniquement des essais dans `/tmp`. `banned_ko-effect_07c1f` et l’animation KO restent intacts.

## Trois effets encore blancs à examiner

Source du `dash` actuel : `Mod a faire/Fichier modifier a adapter/dash/SFX_1.swf`.

- `a_GravityCancelFX` — sprite 491, shapes 477–490, 14 frames utiles ; la frame 15 est vide.
- `a_DodgeCooldown` — sprite 500, shapes 492–499, 8 frames.
- `a_DodgeFXV2` — sprite 559, shapes 553–558, 6 frames.

Total : **28 shapes et 28 frames avec contenu présentées**. Aucune approbation individuelle n’a encore été donnée.

## Deux essais de palette

Les planches `comparison/sheet_01.png` à `sheet_07.png` montrent, pour chaque frame utile : **base / dash actuel / Gold générique / Gold sélectif**.

- **Gold sélectif — proposition la plus cohérente avec le dash existant** : 63 enregistrements RGB changés et 20 enregistrements de halo conservés. Les correspondances utilisées sont `166,166,166 → 101,48,11`, `224,224,224 → 217,171,37` et `255,255,255 → 245,230,137`. Les halos gris `204,204,204` et bleu `205,214,255`, pour lesquels il n’existe pas de correspondance sûre dans les adaptations existantes, sont conservés.
- **Gold générique — alternative non approuvée** : 83 enregistrements RGB changés ; toutes les couleurs sont passées par la rampe Gold générique. Le rendu est plus jaune uniforme et diffère des bruns dorés du dash actuel.

Le Gold sélectif est donc proposé pour revue, mais **pas pour installation automatique**.

## Adaptations déjà présentes — aucune nouvelle recoloration

Les planches `already_adapted/sheet_01.png` à `sheet_06.png` servent de contrôle :

- `SFX_1.swf` : `a_DashForward`, `a_DashDust01`, `a_DashBack`, `a_JumpDust01`.
- `bones/Bones_Ahsoka.swf` : `a_FullSpeedDodgeSFX2`, `a_FullSpeedDodgeSFX`, `a_DodgeFX`. Le halo bleu de `a_DodgeFX` est conservé dans l’adaptation existante.
- `bones/Bones_Player.swf` : les douze sprites `a_GravityCancelFXFrost01` à `a_GravityCancelFXFrost12`.

Les adaptations wall-slip déjà dorées ne sont pas reprises. `a_nojumpSweatRain` et `a_JumpDust02` ne font pas partie de ce lot.

## Exclus et mises en attente

- `a_GravityCancelFXFrost_Ready` : son nom `SymbolClass` pointe vers un ID sans `DefineSprite` local dans les fichiers dash et base ; il est exclu.
- `a_SwooshHSpin` : sprite local 67 / shape 66 dans le dash (61 / 60 dans la base), effet de spin de marteau sans rapport avec ce lot ; il est exclu et montré dans `holds/sheet_01.png`.
- Les noms d’animations dash/dodge/jump qui ne correspondent pas à un sprite local dans Ahsoka ou Player ne sont pas modifiés.
- Aucun corps, aucune arme, aucun pickup, aucune animation KO et aucun fichier sous `banned_ko-effect_07c1f` ne sont ciblés.

## Contrôles techniques

- 1 277 tags conservés ; les tags non-shapes et les shapes non sélectionnées sont identiques octet par octet.
- Dans les deux essais, seuls les octets RGB des 28 shapes sélectionnées changent ; les octets alpha sont conservés.
- Aucune shape sélectionnée n’est partagée avec un autre sprite local ; aucune référence locale inconnue ni erreur de décodage des shapes.
- 158 aperçus Ruffle pour l’ensemble de la revue, sans échec de rendu. Il s’agit de captures statiques, pas d’une validation en jeu.
- Détail machine-readable : `review_data.json` et `validation.json`.

## Décision demandée

Indiquez les **noms exacts des effets approuvés** et la palette choisie : `selective` ou `generic`. Sans réponse, tout reste en revue et rien n’est installé. Ne pas utiliser `adapt_fx_mods.py --apply` avant cette validation individuelle et les contrôles finaux.
